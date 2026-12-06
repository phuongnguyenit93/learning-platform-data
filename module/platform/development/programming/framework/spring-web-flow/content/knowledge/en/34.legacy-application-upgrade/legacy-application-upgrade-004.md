# Comparing Web Flow 2.x, 3.x, and 4.x With Spring Framework When Upgrading a Legacy Application

A Spring MVC application using Spring Web Flow from years ago may still reliably run registration, ordering, or approval wizards. Yet when upgrading Spring Framework, Spring Boot, Java, or the servlet server, you cannot just swap the `spring-webflow` version and expect every old flow to behave as before. Changes across the **Java baseline**, **`javax.*` → `jakarta.*`**, **Servlet API**, **Spring Security**, **JSF**, **view technologies**, and **binding security mechanisms** can prevent the application from compiling, starting up, or resuming an execution.

This lesson belongs to the **Legacy Application Upgrade** chapter of the `SPRING_WEB_FLOW` module. Its goal is to **compare the three Spring Web Flow generations—2.x, 3.x, and 4.x—against the corresponding three Spring Framework generations**, then build a verifiable upgrade roadmap. Spring Web Flow still structures multi-step journeys with states, events, transitions, subflows, form binding, and scopes, but **runtime compatibility is decided by the entire stack**, not flow XML syntax alone.

> **Lookup reference date: 2026-11-25.** Per the official sources listed at the end of this lesson, the 3.x branch has public release `3.0.2` (2026-06-10); the 4.x branch lists `4.0.2` (2026-11-19) in GitHub Releases. These version numbers are **point-in-time references at writing**, not constants for all future upgrades. Verify release notes, advisories, and support policies before choosing an actual version.

After this lesson, you will be able to:

- Distinguish **Spring Web Flow versions** from **Spring Framework/Spring Boot versions**.
- Read the comparison matrix of Web Flow **2.5.x ↔ Framework 5**, **3.0.x ↔ Framework 6**, and **4.0.x ↔ Framework 7** along with Java/Servlet/Jakarta requirements.
- Identify affected layers of a legacy app: dependencies, Java namespaces, JSP/JSF, Tiles, validation, Spring Security, MVC, and the flow repository.
- Plan a phased upgrade with criteria for **build, tests, smoke tests, security, and rollback**.
- Detect and fix common errors when the framework shifts major versions while flow XML still looks "valid."
- Analyze two Web Flow security issues disclosed in June 2026 and select appropriate patched releases.

## 1. Identify the "Two Version Axes" Correctly

**Spring Web Flow** is a library that integrates with **Spring Web MVC** to orchestrate stateful journeys across multiple requests. **Spring Framework** provides the IoC, MVC, validation, conversion, and transaction infrastructure. **Spring Boot** (if used) supplies dependency management, defaults, and runtime packaging. These are products with **separate release schedules**.

Example Maven dependency:

```xml
<dependency>
    <groupId>org.springframework.webflow</groupId>
    <artifactId>spring-webflow</artifactId>
    <version>3.0.2</version>
</dependency>
```

This selects **Spring Web Flow 3.0.2**; it does not mean the application uses **Spring Framework 3.0.2**. Actual versions of `spring-core`, `spring-webmvc`, and other modules are still governed by a BOM, dependency management, or build configuration.

Keep these distinct:

| Concept | Target | What Not to Infer |
| --- | --- | --- |
| `spring-webflow:3.0.2` | Web Flow library version | Not Spring Framework 3.0 |
| `spring-webmvc:6.x` | MVC module version in Spring Framework | Does not prove Web Flow 2.x runs compatibly |
| Spring Boot `3.x` | Spring Boot BOM and app platform | Does not guarantee modules outside Boot's ecosystem were upgraded |
| Java 17 | Compile and runtime JDK | Does not automatically replace `javax.servlet` with `jakarta.servlet` |
| Servlet 6.1 | Web container API/constraint | Cannot assume an older container supports it |

**First principle:** lock in a **compatible version set** covering Spring Web Flow, Spring Framework, Spring Security, Servlet container, Java, JSF, and view libraries—never upgrade one JAR in isolation.

## 2. Comparison Matrix of Web Flow 2.x, 3.x, and 4.x

The table below focuses on common upgrade lines. Within 2.x, **Web Flow 2.5.x** is the generation aligned with Spring Framework 5; earlier 2.0–2.4 branches are older still and require checking their own requirements rather than mechanically applying 2.5 requirements.

| Criterion | Web Flow **2.5.x** | Web Flow **3.0.x** | Web Flow **4.0.x** |
| --- | --- | --- | --- |
| Target Spring Framework generation | **5.x** | **6.x** | **7.x** |
| Minimum JDK baseline per branch docs | **Java 8+** | **Java 17+** | **Java 17+** |
| Servlet API | **`javax.servlet`** generation; 2.5 sets **Servlet 3.1** baseline | **`jakarta.servlet`** generation, matching Spring 6/Jakarta EE | **Servlet 6.1**, matching Spring 7/Jakarta EE 11 |
| Jakarta platform | Java EE / `javax.*` namespaces for relevant EE APIs | Moves to **Jakarta EE**; Spring 6 uses `jakarta.*` namespaces | **Jakarta EE 11** |
| JSF/Faces if using Faces integration | **JSF 2.2+** (`javax.faces` namespace) | **Jakarta Faces 4.0+** | **Jakarta Faces 4.1+** |
| Spring Security to audit | Generation matching Framework 5 | Generation matching Framework 6 | Generation matching Framework 7 |
| Biggest upgrade scope | Running on older Java 8/Framework 5 stack | **Java 17 + javax→jakarta**, views/dependencies | **Framework 7 + Servlet 6.1 + Jakarta EE 11** |
| Confirmed public release at writing | `2.5.1.RELEASE` (legacy, has advisories) | `3.0.2` | `4.0.2` |

These baselines come from official documentation:

- [Web Flow 2.5.1: Java 8, Spring 5 requirements](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/html/introduction.html) and [What's New 2.5: Servlet 3.1, JSF 2.2, module changes](https://docs.spring.io/spring-webflow/docs/2.5.0.RELEASE/reference/html/whatsnew.html).
- [Web Flow 3.0.2 Reference: Java 17, Spring Framework 6.0+](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/) and [Web Flow 3.0.0 announcement](https://spring.io/blog/2023/07/13/spring-web-flow-3-0-0-released/).
- [Web Flow 4.0.1 Reference: Java 17, Spring Framework 7.0, Servlet 6.1](https://docs.spring.io/spring-webflow/docs/4.0.1/reference/) and [4.0.2 release listing](https://github.com/spring-projects/spring-webflow/releases).

### How to Read This Table Correctly

- **These are target platform groupings, not a promise that every patch release matches every Framework patch release.** Use release notes, dependency trees, real APIs, and integration tests.
- Web Flow 2.5 docs stated **Spring 5.0 or higher** at release time. Do not interpret that as proof that Web Flow 2.5 is **automatically compatible with Spring Framework 6/7**; the `javax`/`jakarta` barrier across majors is real.
- 3.0.2 docs mention **Spring Framework 6.0 or higher**, but this does not replace verifying the concrete 4.x baseline when choosing Spring 7. To upgrade an application to Spring Framework 7, **prefer the Web Flow 4.x line** built for that platform.
- For Spring Boot, the common mapping is **Boot 2.x → Spring Framework 5**, **Boot 3.x → Framework 6**, **Boot 4.x → Framework 7**. However, the Web Flow dependency can be declared separately; always inspect the BOM and resolved dependencies.

## 3. The Most Critical Change Going From 2.x to 3.x

Web Flow **3.0.0** was released to support the **Spring Framework 6**, Java 17, and Jakarta EE generation. For legacy apps, this is usually the hardest segment of the upgrade because changes extend well beyond flow logic.

### 3.1. Migrating Java EE Namespaces to Jakarta EE

Java EE APIs were moved by Jakarta EE into the `jakarta.*` namespace. A Web Flow 2.5 app using Spring MVC/JSF might contain imports such as:

```java
// Example from legacy Web Flow 2.5 / Framework 5 stack:
import javax.servlet.http.HttpServletRequest;
import javax.validation.constraints.NotBlank;
import javax.persistence.Entity;
import javax.faces.context.FacesContext;
```

In the Framework 6/Jakarta ecosystem, the counterparts typically become:

```java
// Example after moving to the Jakarta stack:
import jakarta.servlet.http.HttpServletRequest;
import jakarta.validation.constraints.NotBlank;
import jakarta.persistence.Entity;
import jakarta.faces.context.FacesContext;
```

**Do not blindly replace every `javax.` string across source code.** Java SE packages such as `javax.crypto`, `javax.net`, and `javax.management` do not automatically become `jakarta.*`. Migrate only the Jakarta EE APIs actually within scope.

Also inspect:

- Servlet filters, listeners, custom `HttpServletRequestWrapper`, upload/multipart handling.
- Bean Validation annotations and compatible providers.
- JPA entities, Hibernate, and `AttributeConverter` implementations.
- JSF listeners, converters, validators, tag libraries, and `.xhtml` views.
- Legacy Servlet/JSP/EL libraries still pulling `javax.*` transitively.

### 3.2. Web Flow XML Namespace Does Not Change to `jakarta`

The **XML namespace defining Spring Web Flow** and the **Java packages of EE APIs** are two separate concerns. Flow XML continues to use the matching Spring namespace, for example:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow-2.0.xsd">
    <view-state id="details" view="orders/details">
        <transition on="next" to="review" />
    </view-state>
    <view-state id="review" view="orders/review" />
</flow>
```

This illustrates **a flow structure** using Spring's namespace; schema URLs should be verified against your specific version/configuration. Do not change `http://www.springframework.org/schema/webflow` into an invented `jakarta` namespace. Flow XMLs can preserve most of their state/transition structure while surrounding Java code and dependencies undergo significant updates.

### 3.3. Auditing Tiles and View Rendering

Spring Web Flow 3.0.0 was announced with the note that **Tiles was not migrated to Jakarta EE** in the upgraded samples; the `booking-mvc` sample switched to **Thymeleaf Layouts**. For legacy apps using Tiles:

- Locate every `TilesViewResolver`, layout definition, and template depending on Tiles.
- Choose a view/layout solution with a version compatible with Spring Framework 6/Jakarta (such as Thymeleaf and a compatible layout dialect).
- Keep the flow's **logical view IDs** where possible while updating the view mapping layer, minimizing edits inside flow XML.
- Retest form fields, error messages, execution URLs, CSRF, and post-POST redirects.

Do not assume "flow XML parses" means the upgrade succeeded if the old view resolver can no longer initialize.

### 3.4. JSF/Faces: Check Both Versions and Integration

Documentation explicitly specifies:

- Web Flow **2.5**: JSF **2.2+** (`javax.faces` base).
- Web Flow **3.0**: Jakarta Faces/JSF **4.0+**.
- Web Flow **4.0**: Jakarta Faces/JSF **4.1+**.

If using `spring-faces`, upgrade it **alongside the target Web Flow line**, and check `FacesServlet`, `JsfFlowHandlerAdapter`, JSF component libraries, `FacesContext`, AJAX, and multipart support. You cannot conclude JSF is compatible just from updating `spring-webflow` core while the UI still runs an old Faces version.

If the project uses pure MVC + JSP/Thymeleaf, **do not add `spring-faces`** simply because Spring Web Flow offers JSF integration.

## 4. Going From Web Flow 3.x to 4.x: Raising the Framework 7 Baseline

Web Flow 4.0.x is built for **Spring Framework 7.0**, **Java 17+**, and **Servlet 6.1**. According to the 4.0 reference documentation, JSF integration requires **Faces 4.1+**. Web Flow **4.0.2** is listed in GitHub Releases on **2026-11-19**, upgrading dependencies to **Spring Framework 7.0.11** and **Spring Security 7.0.9**, along with an enhancement to `ExpressionParser` checks.

**What to understand:** 4.0.2 declaring or upgrading its dependencies does not mean any Spring 7 application will work just by changing one number. Review BOM management, dependency alignment, and APIs supplied by the container.

Items commonly needing review:

| Item | 3.x → 4.x Situation | How to Verify |
| --- | --- | --- |
| Spring Framework | 6.x → 7.x | Deprecated/removed APIs, MVC, expression/binding, lifecycle |
| Spring Security | Branch compatible with Framework 7 | Filter chain, authentication/authorization config, `SecurityFlowExecutionListener` |
| Servlet container | **Servlet 6.1** | Server/app server or embedded container fully supporting the new API |
| Jakarta EE | Moves to **Jakarta EE 11** baseline | Servlet/JSP/EL/Validation/Persistence dependencies, dependency tree |
| JSF | Faces 4.0 → **4.1+** if used | JSF implementation, component libraries, and integration |
| Spring Boot (if used) | Typically Boot 3.x → Boot 4.x | BOM, starters, servlet runtime, config/extension points |
| Test infrastructure | Legacy test/mock suites | Test runner, Spring Test, security tests, and how flows launch/resume |

A container supporting only an older Servlet API **does not meet** the Web Flow 4.0 baseline. Pay particular attention to WAR-packaged apps deployed to an application server managed by another team: bumping dependencies in the WAR does not upgrade the Servlet API provided by the server.

Spring Boot 4 also has its own migration guide and relies on Jakarta EE 11/Servlet 6.1. Verify the real runtime environment instead of inferring compatibility from JDK 17 alone.

## 5. Choosing an Upgrade Path Based on Application State

There is no single mandatory path for every system. Paths can be categorized as follows:

| Current State | Reasonable Target | Prerequisites Before Switching |
| --- | --- | --- |
| Web Flow 2.5 + Framework 5, needing short-term stability | Verify whether patches/security support remain available; plan exit from legacy line | Have a mitigation plan for advisories and end-of-support dates |
| Web Flow 2.5 + Framework 5, targeting Spring Boot 3 | Web Flow **3.0.2** + Framework **6.x**, Java 17, and Jakarta | `javax→jakarta`, Tiles/JSF, and dependency compatibility resolved |
| Web Flow 3.0.0/3.0.1 + Framework 6 | **3.0.2** or a newer verified 3.x patch | Regression tests; address disclosed CVEs |
| Web Flow 3.x + Framework 6, targeting Spring Boot 4/Framework 7 | Web Flow **4.0.2** or a newer verified 4.x release | Servlet 6.1, EE 11, and Faces 4.1 where needed |
| Web Flow 2.x, final target is Framework 7 | Can use **3.x/Framework 6 as a checkpoint** before 4.x/Framework 7 | Build/test each checkpoint independently; no need to release intermediate milestone to prod if unnecessary |

**A checkpoint does not have to be a production deployment.** For very old systems, stepping through a 3.x-compatible branch in testing separates "Java/Jakarta" issues from "Framework 7/Servlet 6.1" issues. However, if the app is small and has solid test coverage, upgrading directly from 2.x to 4.x on a dedicated branch is viable; just expect a larger batch of concurrent changes.

### Version Decision Flow

```mermaid
flowchart TD
    A["Using Spring Web Flow 2.x / 3.x?"] --> B{"Target Spring Framework?"}
    B -->|"Keep 5.x"| C["Legacy Web Flow 2.5.x: assess support and advisories"]
    B -->|"6.x"| D["Pick verified Web Flow 3.0.2+"]
    B -->|"7.x"| E["Pick verified Web Flow 4.0.2+"]
    D --> F["Java 17 + Jakarta namespace + view migration"]
    E --> G["Java 17 + Servlet 6.1 + Jakarta EE 11"]
    C --> H["Risk management and upgrade plan"]
    F --> I["Build / Integration / Security tests"]
    G --> I
    H --> I
    I --> J{"Runtime and business behavior compatible?"}
    J -->|Yes| K["Canary / release with rollback"]
    J -->|No| L["Fix dependencies, source, views, flows and retest"]
    L --> I
```

In this diagram, `+` after a version means **a higher patch release on the same branch if verified at upgrade time**, not a claim that all higher numbers exist or are unconditionally compatible.

## 6. Pre-Upgrade Inventory: Do Not Start by Changing Dependencies

Investigate **the actual source code and application behavior**, rather than relying on filenames or an outdated description of the legacy project.

### 6.1. List Platform Versions

Record at least:

- Java compiler/runtime and the version actually deployed.
- Spring Framework (`spring-core`, `spring-context`, `spring-webmvc`), and Spring Boot if present.
- Spring Web Flow (`spring-webflow`, `spring-binding`, `spring-faces`, `spring-js-resources` if present).
- Spring Security, Spring Data/JPA, Hibernate, Bean Validation, JSF, Servlet API.
- View stack: JSP, Thymeleaf, Tiles, Facelets, jQuery/Dojo, AJAX/fragments.
- Container: Tomcat/Jetty/app server; `jar` or `war` packaging type.
- Session mechanisms, flow execution repository, clustering, serialization/snapshots, and timeout handling.

With Maven, you can refer to:

```bash
./mvnw -DskipTests dependency:tree
./mvnw -DskipTests help:effective-pom
```

With Gradle, you can refer to:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-webflow --configuration runtimeClasspath
```

These are **sample commands for learners to run against their own projects**; this lesson does not execute builds or infer the dependency state of a specific repository. Inspect both direct dependencies and transitively pulled JARs: a legacy library can retain `javax.servlet-api` or an incompatible `spring-webmvc` version.

### 6.2. Inventory Web Flow Integration Points

```text
FlowRegistry / flow definitions
  ├─ XML states, transitions, subflows, input/output
  ├─ <binder>, validators, converters, expression parser
  └─ security rules: <secured>

Spring MVC
  ├─ FlowHandlerMapping + FlowHandlerAdapter
  ├─ ViewResolver (JSP, Thymeleaf, Tiles...)
  ├─ Resource mapping, multipart, CSRF
  └─ Launch/resume URLs, redirects

Runtime
  ├─ FlowExecutor + FlowExecutionRepository
  ├─ Session/snapshot/serialization, timeout
  ├─ SecurityFlowExecutionListener
  └─ Spring services, transactions, JPA/JSF integration
```

During the inventory, do not overlook **code using internal classes or extension points** of Web Flow. SPIs, expression parsers, converters, listeners, and security configs may require changes even when simple flow XMLs still parse.

## 7. Safe Upgrade Process Through Six Checkpoints

### Checkpoint 1 — Lock Platform and Patch Versions

Select a version set: Web Flow 3.0.2/Framework 6 or Web Flow 4.0.2/Framework 7 as required. Review release notes, advisories, Maven dependencies, and Java/Servlet/JSF baselines. Never pick a version with known security vulnerabilities when a compatible patched release exists.

### Checkpoint 2 — Upgrade Java/Container First on a Separate Branch

For Web Flow 3.x/4.x targets, ensure JDK 17+ and build/test tooling work. If targeting 4.x, pick a Servlet 6.1 runtime. Distinguish the Java compiler version from the Java runtime on the deployment host; a green CI build on JDK 17 does not prove the server runs that JDK.

### Checkpoint 3 — Migrate APIs and View Libraries

For 2.x → 3.x, migrate Java EE APIs to `jakarta.*`, upgrade matching JSF/Validation/JPA/Servlet libraries, and replace Tiles or incompatible view libraries. Resolve compiler errors and dependency conflicts before running flows.

### Checkpoint 4 — Upgrade Spring MVC, Web Flow, and Security Configs

Verify that `FlowRegistry`, `FlowExecutor`, `FlowHandlerMapping`, `FlowHandlerAdapter`, and `SecurityFlowExecutionListener` beans exist and wire cleanly in the context. Check custom classes, namespaces, bean scopes, converters/validators, and view resolver behavior.

### Checkpoint 5 — Test Real User Journeys

Step through a simple flow, a multi-step wizard, validation errors, subflows, Back/Refresh, the same execution in two tabs, session expiration, security, and submission idempotency. Check both HTTP responses and database state; many bugs only trigger when resuming an execution.

### Checkpoint 6 — Release With Rollback

Deploy to a canary or production-like staging environment, measuring unrecoverable `FlowExecution` errors, binding errors, 403/CSRF failures, session timeouts, and duplicate writes. Prepare both a code rollback path **and** a database schema compatibility/recovery plan; do not assume a serialized execution from an old version can resume under the new version.

### Rules for Active Executions During Rolling Deployment

Across a Web Flow major upgrade, changes in classes, scoped objects, or serialization can prevent executions **saved by an old node/version** from restoring in new code. In a clustered system:

1. Explicitly decide whether open wizards must survive across deployments.
2. If compatibility cannot be guaranteed, design **session draining**, safe restart redirects, or recovery via **persisted drafts**.
3. Verify session affinity, shared execution repositories, serialization, and object versioning.
4. Do not treat a user seeing a cached browser page as proof that the execution is still valid.

This is a **deployment risk**, not a claim that no Web Flow versions can ever resume executions across updates. Outcomes depend on the repository, object graphs, and actual deployment strategy.

## 8. Dependency Migration Examples and What Not to Copy Blindly

### 8.1. Maven With Web Flow 3.x Target

```xml
<!-- Example: target Spring Framework 6 / Java 17 / Jakarta -->
<dependency>
    <groupId>org.springframework.webflow</groupId>
    <artifactId>spring-webflow</artifactId>
    <version>3.0.2</version>
</dependency>
```

If the application uses JSF/Faces, add `spring-faces` **at the matching compatible version** per the relevant docs and use Jakarta Faces 4.0+. Do not add Faces to a project that uses only Spring MVC/JSP.

### 8.2. Maven With Web Flow 4.x Target

```xml
<!-- Example: target Spring Framework 7 / Servlet 6.1 / Jakarta EE 11 -->
<dependency>
    <groupId>org.springframework.webflow</groupId>
    <artifactId>spring-webflow</artifactId>
    <version>4.0.2</version>
</dependency>
```

**This is an example of the Web Flow dependency only**, not a complete POM. In Spring Boot apps, dependency management may govern Spring and Servlet library versions. In standalone Spring Framework apps, proactively align the dependency set. Never put `spring-webflow:3.x` and `spring-webflow:4.x` on the classpath simultaneously to "improve compatibility."

### 8.3. Flow XML Usually Changes Less Than Java Configuration

Familiar elements like `<view-state>`, `<action-state>`, `<transition>`, `<subflow-state>`, `<input>`, and `<output>` remain core concepts. Therefore:

- **You do not need to rewrite every flow XML into Spring MVC controllers** if the goal remains running multi-step wizards.
- However, you must test expression evaluation, binding, validators, converters, exception handling, form models, `on-render`, and AJAX.
- For flows with `view="..."` pointing to legacy Tiles/JSF, failures may occur in the view layer even while transitions remain intact.
- When changing runtimes, verify stateful sessions/repositories, redirects, execution continuation URLs, and CSRF.

Syntactically valid flow XML **does not prove** full compatibility when running on Spring Framework 6/7.

## 9. Two Security Issues Disclosed in 2026

On **2026-06-10**, Spring released **Spring Web Flow 3.0.2** and **4.0.1** to fix two vulnerabilities. This is a practical reason to target patched branches rather than settling for "it runs functionally."

| Advisory | Main Impact/Conditions | Public Fixed Releases Per Advisory |
| --- | --- | --- |
| **CVE-2026-40985** — Data Binding With Unified EL Parser | App configures `WebFlowELExpressionParser`/`ELExpressionParser`, does not enable `useSpringBinding=true`, and a view-state omits a `<binding>` allowlist; risks malicious Unified EL expression evaluation | **3.0.2**, **4.0.1** or later in their respective lines |
| **CVE-2026-40986** — JS RemotingHandler Renders Non-HTML Responses as HTML | Involves `spring-js-resources` and Spring-Dojo.js used for AJAX, potentially enabling scripting when error responses reflect data | **3.0.2**, **4.0.1** or later in their respective lines |

Affected versions listed in the advisories include Web Flow `2.5.1.RELEASE` and earlier, `3.0.0`–`3.0.1`, and `4.0.0`. Version **2.5.2** is listed as a fix for **Enterprise Support customers**, **not a public OSS release** equivalent to `3.0.2`/`4.0.1`. Therefore, do not tell Maven Central users to simply pick `2.5.2` without checking distribution channels and support entitlement.

Verification sources:

- [CVE-2026-40985 — Spring Security Advisory](https://spring.io/security/cve-2026-40985/).
- [CVE-2026-40986 — Spring Security Advisory](https://spring.io/security/cve-2026-40986/).
- [Web Flow 3.0.2 and 4.0.1 Release Announcement](https://spring.io/blog/2026/06/10/spring-webflow-4-0-1-and-3-0-2-available-now/).

**Security lesson:** saying "we upgraded Spring Framework" is not enough. You must inspect the **actual Web Flow version**, optional modules like `spring-js-resources`, the expression parser, and how input binding is configured. Even on patched releases, maintain form DTOs, explicit `<binder><binding ... /></binder>` allowlists, validation, CSRF, and service-level object authorization as defense-in-depth layers.

## 10. Layered Legacy Application Compatibility Checklist

| Layer | Verification Question | Passing Evidence |
| --- | --- | --- |
| **Build** | Any conflicts in `spring-*`, Servlet/Validation/JPA/JSF, Jackson, Hibernate? | Clean dependency tree; build from source completes |
| **Java** | Do source/target JDK and runtime meet the baseline? | Both CI and servers run the chosen JDK |
| **Namespace** | Any EE `javax.*` packages remaining in code/transitives? | Compiles/tests against Jakarta libraries; no `ClassNotFoundException` |
| **Servlet** | Does the container support the target API? | WAR/JAR deploys cleanly on a baseline-compliant container |
| **MVC** | Do `FlowHandlerMapping`/`FlowHandlerAdapter` and resource URLs work? | Flows launch and resume over HTTP |
| **Flow XML** | Do state, transition, subflow, and input/output definitions parse and execute? | Flow tests pass across success, cancel, and error branches |
| **View** | Do JSP/Thymeleaf/JSF/Facelets, Tiles replacements, layouts, and forms work? | Rendering, binding/validation, CSRF, and AJAX succeed |
| **Binding/EL** | Are converters/validators, EL parser, and binder allowlists right? | Valid inputs pass; malicious inputs and over-posting are rejected |
| **Security** | Do authentication, `<secured>` listeners, method security, and resource access work? | 401/403/redirect tests pass; DB remains unchanged when denied |
| **Persistence** | Do transactions, JPA, optimistic locking, and unique constraints hold? | Commit/rollback behaves cleanly; no duplicate writes on retry |
| **Execution state** | Do sessions, snapshots, serialization, and timeouts work? | Resume, Back/Refresh, two tabs, and failover/redeploy meet goals |
| **Operations** | Are metrics, correlation IDs, rollback, and incident reproduction ready? | Runbooks, dashboards, and canary/rollback plans tested |

Do not declare migration complete just because three paths like "Home → Step 1 → Success" ran. With Web Flow, bugs frequently hide in **back navigation, refresh, validation, subflows, sessions, and concurrent actions**.

## 11. Post-Upgrade Journey Test Matrix

Consider a `checkout` flow consisting of `contact → shipping → review → placeOrder → completed`, where `shipping` invokes an address-selection subflow.

| Scenario | Capture Before Upgrade | Verify After Upgrade |
| --- | --- | --- |
| **Launch** | Entry URL, required inputs, initial state | Identical behavior or approved changes; no unintended business data created |
| **Next** | Events and bound model | Event still selects the right transition; form values remain intact |
| **Back** | Is form input retained? | Form is not lost due to scope/entry-action changes |
| **Cancel** | Is validation bypassed? | Canceling on an invalid form still ends or returns per rules |
| **Validation** | How errors are rendered | Bean Validation/provider compatible; invalid inputs blocked |
| **Nested form** | `address.city` property, converters | Binder handles nested objects/allowlists accurately |
| **Subflow** | Input/output/outcomes | Parent pauses, child executes, pop resumes the right state |
| **PRG/Refresh** | Does POST redirect? | Refresh does not auto-repeat save actions |
| **Double submit** | Is there duplicate protection? | Idempotency/unique constraints still guard against double POST |
| **Two tabs** | Are two executions isolated? | Scopes/executions do not bleed; stale keys handled safely |
| **Session timeout** | Error page and restart path | Clear recovery; stale data never reused |
| **Security** | Flow/state/transition and service permissions | Authorization cannot be bypassed via forged events |
| **AJAX/JSF** | Fragments, JSF lifecycle, error responses | No JS/EL errors; client and server stay synchronized |
| **Transaction** | DB state before/after | Proper commit/rollback, optimistic locking, and consistency |

### Separating Test Types

1. **Service unit tests:** business rules, authorization, validation, idempotency; independent of Web Flow UI.
2. **Flow tests:** `AbstractXmlFlowExecutionTests` or a version-compatible test harness to launch/signal events and verify active states/scopes.
3. **MVC/Web Flow integration tests:** launch/resume URLs, cookies, execution keys, POST, redirects, form binding/CSRF, and exception handling.
4. **End-to-end browser tests:** Back/Forward/Refresh, multiple tabs, validation errors, AJAX/JSF, timeouts, and real UX.
5. **Database integration tests:** transactions, concurrent updates, unique constraints, and repeated submission outcomes.

Specific test API names and setup depend on your Web Flow/Spring Test version; do not copy test code using internal classes from 2.5 into 4.0 without checking current dependency/test APIs.

## 12. Common Upgrade Failures and How to Isolate Them

| Symptom | Suspected Root Cause | What to Do |
| --- | --- | --- |
| `ClassNotFoundException: javax.servlet...` | Legacy library uses Java EE on a Jakarta runtime | Find the dependency pulling `javax.servlet` and upgrade/replace it |
| `NoClassDefFoundError: jakarta.servlet...` | Runtime/container lacks the required Jakarta Servlet API | Upgrade container to the target baseline; do not mix servlet APIs |
| Spring `NoSuchMethodError` | Major/patch dependency mismatch | Inspect dependency tree, BOM, and actual compiled artifacts |
| Flow registry fails to load | XML schema or config beans no longer valid | Read root cause; inspect registry and integration config |
| State transitions without rendering | Incompatible Tiles/JSF/ViewResolver | Fix view technology, resolvers, and resource mappings |
| Form validation does not run or provider fails | `javax.validation`/Jakarta Validation mismatch | Align annotations, provider, and validator configuration |
| `<secured>` does not block events | Missing listener or SecurityContext config | Inspect `SecurityFlowExecutionListener`, filters, and integration tests |
| AJAX HTML/error rendering fails | Legacy client JS or `spring-js-resources` module | Check advisories, update JS stack, check content types/errors |
| Back/Refresh loses wizard state | Repository, snapshot, serializer, redirect | Test execution URLs, scopes, session timeouts, and serialization |
| Green deploy, then resume fails post-rollout | Stored executions incompatible with new release | Drain/recover drafts and use an appropriate rolling deploy strategy |
| Duplicate records after upgrade | Insufficient PRG/event/transaction or idempotency | Inspect service transactions and unique/idempotency keys |

When errors appear, classify along **compile → dependency → startup → launch → resume → business commit**. Knowing which stage failed narrows down what to inspect and prevents editing dozens of flow XMLs when the root cause is a JAR or Servlet container.

## 13. Hands-On Exercise: Plan an Upgrade for a Legacy Wizard

Suppose an application runs Java 8, Spring Framework 5.x, Spring Web Flow `2.5.1.RELEASE`, legacy Spring Security, JSP + Tiles views, and a JPA database. It uses a `loanApplication` flow: enter borrower → enter income → select loan plan → confirm; with an identity-verification subflow.

Complete these tasks:

1. **Choose a target:** if aiming for Spring Framework 6, pick Web Flow 3.0.2 as the trial baseline; if aiming for Framework 7, pick Web Flow 4.0.2 and a Servlet 6.1 environment.
2. **Build a dependency table:** list Java, MVC, Security, Web Flow modules, Servlet, JPA, Validation, Tiles, and UI libraries.
3. **List code edits:** search for `javax.servlet`, `javax.validation`, and `javax.persistence` imports; migrate only Jakarta EE APIs.
4. **Redesign views:** replace Tiles with compatible views/layouts while preserving logical view IDs where helpful; verify execution URLs and CSRF.
5. **Preserve flow semantics:** in the parent flow with the identity subflow, confirm the parent still pauses while the child is active, then receives the right outcome and output.
6. **Secure forms:** define `<binding>` allowlists for income and borrower info, excluding `approvedAmount`, `isManagerApproved`, and `ownerId`.
7. **Protect transactions:** invoke the persistence service only upon user confirmation, checking authorization, record state, optimistic locking, and duplicate-submit protection.
8. **Browser testing:** press F5 on a view-state, Back/Forward, validation errors, two independent tabs, the same key in two tabs, and execution timeout.
9. **Security assessment:** cross-check the Web Flow version against CVE-2026-40985/40986 and evaluate exposure conditions for parsers/JS resources.
10. **Write a rollback plan:** specify how open executions are handled at release time, how drafts are recovered, and how committed data is handled.

**Self-Assessment Questions:**

- Why does `spring-webflow:3.0.2` not mean the application uses Spring Framework 3.0.2?
- When moving from Web Flow 2.5 to 3.0, what is the biggest foundational breaking point?
- Which Servlet baseline and minimum Java version does Web Flow 4.0 require?
- Why does Spring Framework 6/7 not automatically guarantee legacy JSF/Tiles libraries still work?
- Does a flow XML that still parses prove form binding and view rendering both work correctly?
- How do the two CVEs disclosed in June 2026 differ in their exposure conditions?
- If a new node cannot deserialize an old execution in a cluster, how should it be handled?
- Why must a migration test Refresh, Back, two tabs, and double submit rather than only the happy path?

## 14. Reference Sources and Keeping Knowledge Current

During an upgrade, prioritize official documentation for the **exact version** and publication date. Sources used to build this lesson:

1. [Spring Web Flow 2.5.1 Reference Guide](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/htmlsingle/) — baseline requirements, configuration, and legacy integrations.
2. [Spring Web Flow 3.0.2 Reference Guide](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/) — Java 17, Framework 6, and Jakarta integrations.
3. [Spring Web Flow 4.0.1 Reference Guide](https://docs.spring.io/spring-webflow/docs/4.0.1/reference/) — Framework 7, Servlet 6.1, and Faces 4.1 baselines.
4. [Spring Web Flow GitHub Releases](https://github.com/spring-projects/spring-webflow/releases) — verify 4.0.2 and newer releases at upgrade time.
5. [Spring Web Flow 3.0.0 Released](https://spring.io/blog/2023/07/13/spring-web-flow-3-0-0-released/) — explains motivation behind Framework 6/Jakarta migration and replacing Tiles.
6. [Spring Web Flow 3.0.2 / 4.0.1 Released](https://spring.io/blog/2026/06/10/spring-webflow-4-0-1-and-3-0-2-available-now/) and the two security advisories cited in Section 9.
7. [Spring Boot 4.0 Migration Guide](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.0-Migration-Guide) — for applications also upgrading Boot/Framework 7.

If the project overview page, reference guide, and GitHub Releases display different versions, **cross-check publication dates and the purpose of each source**. For example, the `4.0.1` reference guide remains useful for the 4.0 baseline, while release `4.0.2` on 2026-11-19 is listed separately under GitHub Releases. For production needs, also verify actual artifacts, patch changelogs, and advisories as of the deployment date.

## Key Takeaways

When upgrading Spring Web Flow, "Web Flow 2.x, 3.x, and 4.x" is never just a minor digit difference. **Web Flow 2.5.x** pairs with **Spring Framework 5, Java 8, and `javax` APIs**; **Web Flow 3.0.x** targets **Framework 6, Java 17, and Jakarta**; **Web Flow 4.0.x** targets **Framework 7, Java 17, Servlet 6.1, and Jakarta EE 11**. A reliable plan aligns dependencies and containers, migrates Java EE → Jakarta where required, replaces incompatible view libraries, preserves flow semantics, addresses security advisories, and tests behaviors specific to stateful web applications. **Matching versions is only the starting condition; correct runtime behavior and operational safety are the completion criteria for an upgrade.**
