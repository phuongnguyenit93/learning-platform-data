# Choosing the Right Web Flow Line for Java and Spring Framework

A **Spring Web Flow (SWF)** application often lives for many years: users step through data entry, confirmation, branching, and subflow invocations; the server must preserve the right `state`, handle `event`s, run `transition`s, bind forms, and protect `flowScope` across multiple HTTP requests. Because Web Flow is tightly coupled to **Spring MVC**, the **Servlet API**, **session mechanisms**, and Spring dependencies, choosing the wrong version line can break the application at startup before the first step of a flow even runs.

This lesson guides you on selecting the right SWF line for **Java**, **Spring Framework**, **Spring Boot (if used)**, and **Servlet/Jakarta EE**, while providing a compatibility verification process before building or upgrading a multi-step application.

> **Information checkpoint: November 25, 2026.** Specific versions are used to illustrate release status at the time of writing. Before starting a new project or deploying to production, verify the documentation for each line, security patches, and the versions tested in your application.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Choose the right **Web Flow 2.5.x, 3.0.x, or 4.0.x** branch based on Java, Spring Framework, and Servlet.
2. Explain why Spring Boot and Spring Web Flow are **two independently versioned products** even though both run on Spring MVC.
3. Detect differences between the `javax.*` and `jakarta.*` namespaces before adding dependencies.
4. Use Maven/Gradle to inspect actual resolved dependencies instead of looking only at declared versions.
5. Plan upgrades so that `state → event → transition` logic, binding, validation, and flow execution sessions continue to work.
6. Recognize security risks and avoid keeping an SWF release with known vulnerabilities.

## 2. Spring Web Flow Version Line Compatibility Map

Generations should be understood as **a platform stack combination**, not just a single JAR version.

| SWF Line | Minimum Java | Target Spring Framework | Servlet / Namespace | Practical fit |
| --- | --- | --- | --- | --- |
| **2.5.x** | Java 8 | Spring Framework **5.x** | Servlet 3.1+ in `javax.servlet.*` | Maintaining legacy Spring 5 applications; evaluate patch sources and upgrade roadmap |
| **3.0.x** | Java 17 | Spring Framework **6.x** | **Jakarta EE** family, `jakarta.servlet.*` | Spring 6 applications, typically Spring Boot 3.x |
| **4.0.x** | Java 17 | Spring Framework **7.0 baseline** | **Servlet 6.1**, `jakarta.servlet.*` | Spring 7 applications, typically Spring Boot 4.x, with a compatible servlet container |

**Sources for technical baselines:** [Web Flow 2.5.1 Reference](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/htmlsingle/), [Web Flow 3.0.2 Reference](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/), [Web Flow 4.0.2 Reference](https://docs.spring.io/spring-webflow/docs/4.0.2/reference/).

A few points for reading the table accurately:

- "Minimum Java" is a **mandatory prerequisite**, not a guarantee that every newer JDK has been tested with your application. Java 21/25 may fit a line requiring Java 17+, but you must still verify the actual JVM, compiler, libraries, and container.
- "Target Spring Framework" is the line you should **pair within the same ecosystem**. For example, the 3.0 docs say "Spring Framework 6.0 or higher", yet once Spring 7 has its own Web Flow 4.0 line, do not assume you can drop SWF 3.0 into a Spring 7 app and skip testing.
- **Web Flow 4.0 has a Spring Framework 7.0 and Servlet 6.1 baseline**; merely upgrading Java from 17 to 21 does not turn Web Flow 3.0 into Web Flow 4.0.
- **Web Flow 2.5** belongs to the Java EE/`javax.*` generation. Changing namespaces in one source file does not make older-generation JARs automatically compatible with Jakarta EE.
- If the application uses **JSF**: Web Flow 3.0 requires JSF 4.0+, and Web Flow 4.0 requires JSF 4.1+; beyond MVC, you must also check JSF integration and the corresponding implementation.

### 2.1. Illustrative Release Milestones

At the time of writing:

| Branch | Release used in examples | Key notes |
| --- | --- | --- |
| 2.5 | `2.5.1.RELEASE` in OSS docs; separate commercial enterprise patches exist | Legacy release, should not be the default for new projects |
| 3.0 | `3.0.2` | June 2026 security update; intended for the Spring 6 platform |
| 4.0 | `4.0.2` (Nov 19, 2026) | Web Flow 4 branch; this release bumps the Spring Framework dependency to 7.0.11 |

Check the release list directly at [spring-projects/spring-webflow/releases](https://github.com/spring-projects/spring-webflow/releases). **The latest Spring Framework version is not automatically the latest version verified with SWF**: check both SWF patches and your application's dependency tree.

## 3. Version Selection Decision Flow

~~~mermaid
flowchart TD
    A["Start: which Java/Spring stack does the system use?"] --> B{"Primary Spring Framework?"}
    B -->|"5.x"| C{"Need to maintain current state?"}
    C -->|"Yes"| D["SWF 2.5.x for legacy; check patches"]
    C -->|"Upgrade planned"| E["Upgrade Java, Servlet, Spring first"]
    E --> F["Re-select SWF for the new platform"]
    B -->|"6.x"| G{"JDK >= 17 and Jakarta?"}
    G -->|"Yes"| H["SWF 3.0.x, latest patch"]
    G -->|"No"| E
    B -->|"7.x"| I{"Servlet >= 6.1?"}
    I -->|"Yes"| J["SWF 4.0.x, latest patch"]
    I -->|"No"| K["Upgrade servlet container/Jakarta stack"]
    K --> J
    B -->|"Other / unclear"| L["Inspect BOM, dependency tree, runtime"]
    L --> B
~~~

The diagram identifies an **initial candidate**. The final decision also depends on Spring Security, JSF if present, the template engine, validation libraries, flow executor configuration, patches, and test results.

### 3.1. Case A — Running Java 8 + Spring Framework 5

An internal service portal built on Spring 5 might use Web Flow 2.5 to keep a multi-step registration screen running. This is a **controlled short-term maintenance** choice, not a template to copy into new projects.

Steps to take:

1. Identify the exact Java runtime, Spring 5.x, Servlet container, and current SWF version.
2. Check available patches for the legacy branch, especially for disclosed vulnerabilities.
3. Audit flow execution endpoints, CSRF, binding, and session timeouts.
4. Plan a roadmap to **Java 17 + Spring 6 + Jakarta + Web Flow 3** or **Spring 7 + Web Flow 4** when infrastructure allows; each jump must be tested separately.

**Do not try to plug SWF 3.0 into a Java 8 JVM.** Version 3.0 requires Java 17 and has dependencies using the Jakarta namespace.

### 3.2. Case B — Spring Boot 3.x / Spring Framework 6.x Project

This is the typical stack for choosing **Web Flow 3.0.x** when the application implements multi-step entry and confirmation screens with Spring MVC.

Before deciding, verify:

- The build runs on **Java 17 or newer**.
- The Servlet API and application libraries use `jakarta.servlet.*`; Bean Validation also follows the matching Jakarta namespace.
- No integration dependencies meant only for Spring 5 or `javax.servlet.*` remain on the code path.
- Choose an **appropriate patched 3.0.x release**, rather than defaulting to 3.0.0 from an old example.

If using Spring Boot, Boot manages many Spring/Servlet dependencies. However, do not assume every `spring-webflow` version is managed by the Boot BOM: inspect effective dependencies and declare the version explicitly if the BOM does not manage that artifact.

### 3.3. Case C — Spring Boot 4.x / Spring Framework 7.x

Choose **Web Flow 4.0.x** as the candidate for the Spring 7 stack. According to the 4.0.2 docs, the baseline includes **Java 17+, Spring Framework 7.0, Servlet 6.1**. Spring Boot 4 moves the baseline to Jakarta EE 11 and Servlet 6.1.

In addition to SWF, check:

- The Servlet container actually supports **Servlet 6.1**; Java 17+ cannot substitute for the Servlet requirement.
- Boot 4 starter declarations; **`spring-boot-starter-webmvc`** is the preferred new starter compared to the older `spring-boot-starter-web` name.
- Differences in Spring Security, validation dependencies, Jackson, template engines, and configuration if upgrading from Boot 3.
- The application still provides the beans connecting `FlowRegistry`, `FlowExecutor`, and MVC handler mapping/adapter per the chosen configuration.
- If using JSF, check **JSF 4.1+** and component library support.

For Spring Framework **7.1** or newer releases beyond the baseline described in the SWF 4.0.2 documentation, verify compatibility through dependency resolution and integration tests before declaring support.

## 4. Web Flow, Spring Framework, and Spring Boot Have Distinct Roles

These three components are often mentioned on a single line in project docs, but their responsibilities differ:

| Component | Responsibility | Examples to inspect |
| --- | --- | --- |
| **Java/JDK** | Runtime, bytecode, compiler, standard API | `java -version`, Java toolchain |
| **Spring Framework / Spring MVC** | IoC container, `DispatcherServlet`, data binding, validation, handler adapters | Resolved Spring `spring-core`, `spring-webmvc` |
| **Spring Web Flow** | Flow execution, `view-state`, `action-state`, events, transitions, subflows, scopes | `org.springframework.webflow:spring-webflow` |
| **Spring Boot** (optional) | Application structure, dependency management, autoconfiguration, embedded server | Boot plugin, BOM, and starters |
| **Servlet container** | HTTP handling, servlet/filter/session | Container matching Spring/Boot's Servlet level |
| **Security, JSF, templating** (if any) | Authorization, UI, integrated components | Version and namespace of each library |

~~~mermaid
flowchart TD
    JVM["Java runtime / JDK"] --> SERVER["Servlet container"]
    SERVER --> MVC["Spring Framework: MVC + IoC"]
    MVC --> WF["Spring Web Flow: FlowExecutor + FlowRegistry"]
    WF --> F["Flow definitions + state + event + transition"]
    WF --> S["Service beans + validation + persistence"]
    BOOT["Spring Boot: application configuration and BOM"] -.-> SERVER
    BOOT -.-> MVC
    BOOT -.-> WF
~~~

The dashed arrows indicate that Boot helps configure and manage dependencies; Boot does not turn Web Flow into a built-in feature of every starter. **Spring Web Flow focuses on Spring MVC/Servlet-based web applications**; do not assume you can drop MVC's `FlowHandlerAdapter` directly into a **Spring WebFlux** stack simply because both carry the name "Spring web".

## 5. Checking `javax` vs. `jakarta` Before Upgrading

This is the critical technical boundary between the **2.5** line and the **3.0/4.0** lines.

| Topic | Spring 5 / SWF 2.5 | Spring 6+ / SWF 3+ |
| --- | --- | --- |
| Servlet request | `javax.servlet.http.HttpServletRequest` | `jakarta.servlet.http.HttpServletRequest` |
| Servlet filter | `javax.servlet.Filter` | `jakarta.servlet.Filter` |
| Bean Validation | `javax.validation.Valid` | `jakarta.validation.Valid` |
| JSF | Java EE–generation JSF APIs | `jakarta.faces.*`, version per Web Flow line |
| Servlet container | Container supporting Java EE/`javax` generation | Container supporting the corresponding Jakarta generation |

An example of the difference you cannot ignore:

~~~java
// Spring 5 / Java EE source:
import javax.servlet.http.HttpServletRequest;
import javax.validation.Valid;

// Spring 6+ / Jakarta EE source (use as replacement when migrating):
// import jakarta.servlet.http.HttpServletRequest;
// import jakarta.validation.Valid;
~~~

These two package sets identify **two different types**, even though the class names look identical. If an old integration expects `javax.servlet.http.HttpServletRequest` while the runtime/framework only provides `jakarta.servlet.http.HttpServletRequest`, failures can happen at compile time, class loading, or bean initialization.

Therefore, inspect **both source code and transitive dependencies**, including custom filters, servlet listeners, JSP/JSF libraries, validation providers, and Web Flow integration JARs. Changing imports in source code does not replace old JARs. Conversely, a system running Java 17 that still uses Spring 5/`javax` does not automatically become Jakarta just because the JDK is newer.

## 6. Dependency Declaration Examples by Platform

### 6.1. Gradle: Spring Boot 3.x with Web Flow 3.0.x

Snippet for **`build.gradle` using Groovy DSL**, assuming the project already has the Java/Spring Boot 3.x plugins and Maven Central repository:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.webflow:spring-webflow:3.0.2'
    implementation 'org.springframework.boot:spring-boot-starter-validation'
}
~~~

`3.0.2` here is a specific version for compatibility study. On another deployment date, choose the appropriate patched version on the 3.0.x branch. `spring-boot-starter-validation` is an example validation implementation; if the application does not need bean validation, decide dependencies based on actual needs.

### 6.2. Gradle: Spring Boot 4.x with Web Flow 4.0.x

Snippet for a project already configured with the Boot 4.x plugin and Java 17+:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-webmvc'
    implementation 'org.springframework.webflow:spring-webflow:4.0.2'
    implementation 'org.springframework.boot:spring-boot-starter-validation'
}
~~~

Spring Boot 4 separates starters more cleanly by technology. If you also use Security, persistence, or Thymeleaf, declare the corresponding dependencies and verify the BOM and versions belong to the same generation. **The two snippets above only describe dependencies, not complete flow execution configuration**: the application must still register `FlowRegistry`, `FlowExecutor`, flow handlers, and view resources.

### 6.3. Maven: Artifact Coordinates Stable Across Lines

Example selecting SWF 4.0.2:

~~~xml
<dependency>
    <groupId>org.springframework.webflow</groupId>
    <artifactId>spring-webflow</artifactId>
    <version>4.0.2</version>
</dependency>
~~~

Other versions keep the same `groupId`/`artifactId` and change the version according to the chosen platform. Declaring the artifact alone does not guarantee complete automatic MVC integration.

### 6.4. Let the BOM Manage Spring Framework, Re-verify SWF

In a Spring Boot application, let **Spring Framework, Spring MVC, and related Spring dependencies** be managed consistently by the active BOM; avoid randomly overriding `spring-core`, `spring-webmvc`, or `spring-context` just to fix compile errors.

An explicitly pinned `spring-webflow` version can pull in transitive libraries. If dependency resolution introduces two Spring generations, looking only at the `implementation` declaration is not enough. You must inspect the version **actually selected** on the runtime classpath.

## 7. Process for Verifying Actual Versions

Run these checks in order on the actual running project:

### Step 1 — Record the Current Baseline

Record at minimum: build JDK; production JDK; Spring Boot if used; Spring Framework; SWF; Servlet container and Servlet API version; `javax`/`jakarta` namespace; JSF if used. Especially for WAR deployments, **the application server runtime may differ from the build environment**.

### Step 2 — Inspect the Dependency Tree

Gradle:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-webflow --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-webmvc --configuration runtimeClasspath
./gradlew dependencyInsight --dependency jakarta.servlet-api --configuration runtimeClasspath
~~~

Maven:

~~~bash
mvn dependency:tree
mvn help:effective-pom
~~~

The commands above are **self-check instructions**, not executed inside this lesson. In WAR applications, Servlet dependencies may be in `provided` scope and thus sometimes absent from the local runtime classpath; check the deployment server configuration as well.

### Step 3 — Check for Generation Mismatch Signals

Situations to resolve before writing flows:

| Finding | Question to answer |
| --- | --- |
| SWF 2.5 with Spring 6 | Why is a `javax` artifact still present in a Spring Jakarta stack? |
| SWF 3.x with Spring 7 | Why hasn't it moved to SWF 4.x with the Spring 7 baseline? |
| SWF 4.x on a container lacking Servlet 6.1 | Does the runtime meet the Servlet contract? |
| JDK 11 + Spring 6/SWF 3 | Can the minimum JDK be upgraded to 17? |
| Multiple versions of `spring-core` / `spring-webmvc` on classpath | Which BOM, constraint, or override selected the final version? |
| Old JSF paired with SWF 3/4 | Can it be upgraded to JSF 4.0/4.1 and matching component libraries? |

### Step 4 — Test a Minimal Flow Configuration

Once dependency resolution is clean, build a tiny flow, for example:

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <view-state id="details" view="booking/details">
        <transition on="next" to="review"/>
    </view-state>
    <view-state id="review" view="booking/review">
        <transition on="back" to="details"/>
        <transition on="confirm" to="done"/>
    </view-state>
    <end-state id="done" view="booking/done"/>
</flow>
~~~

This is an **illustrative flow definition**, excluding Spring MVC/Web Flow configuration and view templates. The goal of the check is to confirm:

1. The application context creates SWF beans and the MVC adapter.
2. The URL opens the right flow, the flow registry loads the XML, and `details` renders.
3. Event `next` transitions to `review`, `back` returns to `details`, and `confirm` ends the flow.
4. When a form model is added, data binds and validates properly; when a subflow is added, input/output is not lost.
5. Session timeout, back/refresh, and multiple open tabs behave according to the repository/flow policy.

A flow running locally does not prove the production environment is ready, especially regarding session stores, reverse proxies, CSP/CSRF, clustered deployment, and JSF.

## 8. Security and Patches Drive Line Selection

Choosing a version is not merely a compile problem. On **June 10, 2026**, Spring published **Web Flow 3.0.2** and **4.0.1** to address two vulnerabilities:

- **CVE-2026-40985**: a data binding issue when an application configures the Unified EL parser under certain conditions.
- **CVE-2026-40986**: `RemotingHandler` in JavaScript remoting could render a non-HTML response as HTML.

For CVE-2026-40985, the official advisory lists affected versions as **SWF 3.0.0–3.0.1**, **4.0.0**, and **2.5.1.RELEASE or earlier**; OSS fixes are **3.0.2** and **4.0.1**. The 2.5 line has patches available through commercial support per the advisory. See [Spring Security Advisory CVE-2026-40985](https://spring.io/security/cve-2026-40985/) and the [3.0.2 / 4.0.1 release announcement](https://spring.io/blog/2026/06/10/spring-webflow-4-0-1-and-3-0-2-available-now/).

Consequently:

- For Spring 6, choose an appropriately **patched SWF 3.0.x release**, rather than stopping at 3.0.0 because of an old example.
- For Spring 7, choose an appropriately **patched SWF 4.0.x release**; at the time of writing, 4.0.2 is available.
- For legacy Spring 5/SWF 2.5, verify supported patch options; if none are available, treat that as a major constraint in the upgrade plan.
- You must still configure **binding whitelists**, validation, and service-level authorization checks. Framework patches do not replace application-layer security controls.

Do not pin the version of just one JAR and ignore Spring Framework, Spring Security, the servlet container, and other advisories. Whenever you change versions, re-run tests for event-handling branches and updatable form fields.

## 9. Upgrading from Web Flow 2.5 to 3.0 or 4.0

Upgrades should proceed across **clear platform boundaries** so failures are easy to isolate.

### 9.1. Inventory Before Changing Dependencies

List:

- Flow XML: `view-state`, `action-state`, `decision-state`, `subflow-state`, `end-state`; events and transitions.
- Java actions, EL expressions, validators, converters, formatters, and custom listeners.
- Configuration of `FlowRegistry`, `FlowExecutor`, `FlowHandlerMapping`/`FlowHandlerAdapter`, `ViewResolver`.
- State storage across `flowScope`, `conversationScope`, HTTP session, and persistence.
- Security rules, CSRF, field binding restrictions, duplicate submission handling.
- Views in JSP, Thymeleaf, Tiles, JSF, or Ajax/fragment rendering.

This makes it easy to separate **runtime compatibility errors** from **flow behavior bugs** after upgrading.

### 9.2. Roadmap from Java 8 / Spring 5 / SWF 2.5

A sensible sequence:

1. **Lock down a baseline** on the old system: re-run business scenarios covering back, cancel, validation, timeout, service errors, and duplicate submission.
2. **Upgrade JDK/runtime** to at least 17; check build plugins and third-party libraries.
3. **Migrate the Servlet/Jakarta stack**: update the container, `javax.servlet`, `javax.validation`, JSF, and related integrations.
4. **Upgrade Spring Framework to 6.x** (if using Boot, pick a matching Boot 3.x) and a **patched SWF 3.0.x**.
5. **Test real flows** and fix changes in templates, binding/conversion/validation, security, and session repository.
6. If the target is Spring 7, perform **a separate upgrade wave** to Spring 7/Boot 4, Servlet 6.1, and SWF 4.x; re-check starters and JSF 4.1 if used.

For example, a project using **Apache Tiles** must review its UI layer: the move from SWF 2.5 to 3.0 was illustrated by Spring dropping Tiles from the sample because Tiles had not migrated to Jakarta; the MVC booking sample switched to Thymeleaf Layouts. See the [SWF 3.0 release announcement](https://spring.io/blog/2023/07/13/spring-web-flow-3-0-0-released/).

### 9.3. Separating Build Errors from Journey Errors

~~~mermaid
flowchart TD
    A["Upgrade version"] --> B{"Build / startup succeeds?"}
    B -->|"No"| C["Fix classpath, JDK, Jakarta, container, bean wiring"]
    B -->|"Yes"| D{"Flow enters first screen?"}
    D -->|"No"| E["Check FlowRegistry, MVC mapping, view resolver"]
    D -->|"Yes"| F{"Events/binding/validation work?"}
    F -->|"No"| G["Check model, converters, validators, transitions"]
    F -->|"Yes"| H["Test session, back, subflow, timeout, service errors"]
    H --> I["Eligible for further testing and deployment"]
~~~

Do not "fix" dependency errors by mixing Spring Framework 5 and 6/7 in the same runtime or forcing an SWF version from another platform line. That easily turns compile errors into `NoSuchMethodError`, `ClassNotFoundException`, or runtime handler failures.

## 10. Test Scenarios After Choosing a Version

A booking application with flow **`details → review → confirm`**, `back`/`cancel` branches, and an information-verification subflow should be tested in at least these cases:

| Scenario | Expected result |
| --- | --- |
| Open flow from valid URL | Enters the right initial state, renders the right view |
| Submit valid form with event `next` | Binds data and follows the right transition |
| Submit form missing a required field | Stays in the current state and displays errors; does not persist business data |
| Event `back` from review | Returns to the defined state without losing the draft unintentionally |
| Call subflow and return result | Input/output between parent flow and subflow is valid |
| Finish with `confirm` | Calls the service once with validated data |
| Click confirm twice | Service/database prevents duplicate processing if business rules require it |
| Refresh/back after flow ends | Handles expired execution in a controlled manner |
| HTTP session expires mid-flow | Shows clear message and a clean path to restart |
| Two tabs or two users | No data mixing, no singleton state leakage |
| Insufficient permission at a step | Server rejects the action, even if the event is sent manually |
| Run in real deployment environment | Servlet container/session store/proxy operate properly |

In particular, an upgrade may **compile cleanly** yet alter form binding or conversion behavior, resulting in wrong data at the review step. Therefore, test from the **user state and event** perspective in addition to checking dependency configuration.

## 11. Common Misconceptions

**"Java 17 means I must use Web Flow 3.0."** False. Java is only one decision axis. Spring Framework 7.0 + Servlet 6.1 points to SWF 4.0; an older Spring 5 app on Java 17 may still be running SWF 2.5.

**"Upgrading Spring Boot automatically upgrades Web Flow."** Never assume this. Spring Boot configures and manages a specific set of dependencies; verify the version of `org.springframework.webflow:spring-webflow` and the runtime classpath.

**"Spring MVC 7 can run on Servlet 5 because both use Jakarta."** Does not meet Web Flow 4.0's baseline: the documentation specifies **Servlet 6.1**. Sharing the Jakarta namespace does not mean the Servlet API level and container are compatible.

**"Always use the newest Web Flow release for a Spring 6 app."** Wrong selection strategy. Pair the Web Flow branch with the matching Spring/Servlet generation; if you want SWF 4, upgrade the entire stack to Spring 7/Servlet 6.1 and test it.

**"Just changing import namespaces finishes migration."** No. You still have transitive JARs, Jakarta Validation, JSF, Spring Security, template engines, sessions, and form binding behavior.

**"Unchanged Flow XML means no testing needed."** No. Valid Flow XML can still change behavior because views, converters, validators, security, or the session repository changed.

## 12. Applied Exercises and Answers

### Exercise A — Pick the Line for Four Systems

Given four projects, choose the SWF candidate along with what to check:

| Project | Current information | Candidate / action |
| --- | --- | --- |
| A | Java 8, Spring Framework 5.3, Servlet `javax` | Legacy SWF 2.5.x; review patches and plan migration |
| B | Java 17, Spring Boot 3.x, Spring Framework 6.x | Patched SWF 3.0.x; verify Jakarta and Spring MVC |
| C | Java 21, Spring Boot 4.x, Spring Framework 7.x, Servlet 6.1 | Patched SWF 4.0.x; verify MVC starter, views, security |
| D | Java 17, Spring Framework 7.x, container only Servlet 5 | **Not yet eligible** for SWF 4; upgrade container to Servlet 6.1 first |

### Exercise B — Reading Dependencies

Suppose a project reports:

~~~text
JDK runtime: 17
spring-core: 6.2.x
spring-webmvc: 6.2.x
spring-webflow: 2.5.1.RELEASE
servlet-api: jakarta.servlet
~~~

Question: why cannot this be considered a compatible combination?

**Answer:** SWF 2.5 belongs to the Spring 5/`javax` generation, whereas the runtime is already on Spring 6/Jakarta. You must identify and remove legacy dependencies, use an appropriately patched SWF 3.0.x release, and then test the flows. Changing imports in controllers alone does not resolve the old SWF JAR.

### Exercise C — Design an Upgrade Plan

For an account registration flow with steps `profile`, `terms`, `review`, `finish`, create a test matrix for migrating from Spring 6/SWF 3 to Spring 7/SWF 4: event types, target states, data kept in `flowScope`, validation errors, outcome on session timeout, and behavior on double submission. Pair each case with a control mechanism in the flow, MVC, service, or database.

## 13. Pre-Lock Checklist for Version Selection

- [ ] Java runtime/build meets the chosen line's baseline.
- [ ] Spring Framework and Spring MVC are from the same generation and managed consistently.
- [ ] SWF matches the platform generation and is on a secure patched release.
- [ ] Servlet container meets the required API level, especially Servlet 6.1 for SWF 4.x.
- [ ] `javax`/`jakarta` namespaces and validation/JSF libraries are consistent.
- [ ] Dependency tree has no conflicting transitive libraries.
- [ ] `FlowRegistry`, `FlowExecutor`, MVC adapter, and view resolver initialize cleanly.
- [ ] Tests for state/event/transition, form binding, validation, subflows, and scopes all pass.
- [ ] Tests for timeout, back/refresh, multiple tabs, CSRF, access control, and duplicate submission all pass.
- [ ] Release notes, security advisories, and integration library support have been cross-checked.

## 14. Official References

1. [Spring Web Flow 2.5.1 — Reference Guide](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/htmlsingle/) — Java 8/Spring 5 requirements, legacy characteristics.
2. [Spring Web Flow 3.0.2 — Reference Guide](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/) — Java 17/Spring 6 baseline, MVC and JSF 4.0 integration.
3. [Spring Web Flow 4.0.2 — Reference Guide](https://docs.spring.io/spring-webflow/docs/4.0.2/reference/) — Java 17/Spring 7/Servlet 6.1 baseline, JSF 4.1.
4. [Spring Web Flow — Releases](https://github.com/spring-projects/spring-webflow/releases) — recent releases and dependency changes.
5. [Spring Boot 4.0 — Migration Guide](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.0-Migration-Guide) — Jakarta EE 11/Servlet 6.1, starters, and migration.
6. [Spring Web Flow 3.0 released](https://spring.io/blog/2023/07/13/spring-web-flow-3-0-0-released/) — transition to Spring Framework 6/Jakarta.
7. [Spring Web Flow 3.0.2 / 4.0.1 security release](https://spring.io/blog/2026/06/10/spring-webflow-4-0-1-and-3-0-2-available-now/) and [CVE-2026-40985 advisory](https://spring.io/security/cve-2026-40985/).

**Technical conclusion:** To choose the right Spring Web Flow line, start from **Spring Framework + Servlet container**, verify the **JDK and Jakarta/Java EE namespace**, and then pick the **matching patched SWF release**. Once dependencies run cleanly, you must test user behavior across every state, event, transition, subflow, and session; only then do you have proof that your multi-step application is truly compatible.
