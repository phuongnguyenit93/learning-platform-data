# Ecosystem-Wide Migration From javax to Jakarta Namespaces

When upgrading a long-running **Spring Web Flow** application (`SPRING_WEB_FLOW` module), migrating from `javax.*` to `jakarta.*` is often one of the widest-impact efforts. The application may combine **Spring MVC**, flow XML, `FlowExecutor`, multi-step forms, validation, security, sessions, JSF, and Servlet deployment libraries. If you only edit `import` statements in Java code, the system may partially compile yet fail at startup or when users submit events to resume flows.

This lesson in the **Legacy Application Upgrade** chapter guides you through identifying the exact Jakarta EE parts to migrate, building a compatibility matrix, migrating layer by layer across dependencies, verifying form binding and multi-step navigation, and planning rollout/rollback. Exact version numbers must be locked using release notes and docs of the **actual target line**; this lesson uses illustrative version placeholders when project data is absent.

## 1. Understand the Nature of the Namespace Change

Starting with **Jakarta EE 9**, many enterprise APIs previously under the `javax.*` namespace moved to `jakarta.*`. This is a change in **package names and Java types**, affecting method signatures, bytecode, dependencies, configurations, and runtime behavior. Two classes with the same simple name in different packages **are not the same type**:

```java
// Legacy Servlet line:
javax.servlet.http.HttpServletRequest

// Jakarta Servlet line:
jakarta.servlet.http.HttpServletRequest
```

A method expecting `javax.servlet.http.HttpServletRequest` cannot automatically accept or substitute for a method expecting `jakarta.servlet.http.HttpServletRequest`. Therefore, you cannot merely rewrite imports in application code while retaining an integration library compiled against the old Servlet line.

```mermaid
flowchart TD
    A["Choose target platform line"] --> B["Verify Java + Spring + Web Flow + Servlet container"]
    B --> C["Inventory active Java EE/Jakarta EE APIs"]
    C --> D["Update dependencies/APIs/configs in a compatible combination"]
    D --> E["Verify classpath and start ApplicationContext"]
    E --> F["Test flows, binding, validation, URLs, sessions"]
    F --> G["Deploy with monitoring and rollback plan"]
```

The ultimate goal is **a cohesive combination of libraries and container**, where components interacting with Jakarta EE use compatible types and Spring Web Flow is confirmed to support that platform.

## 2. Not Every javax Package Changes to jakarta

The most common mistake is running a global find-and-replace of `javax.` with `jakarta.` across the whole repository. Only a subset of Jakarta EE APIs were renamed. Many Java SE APIs retain the `javax` namespace.

| API Group | Legacy Package | Corresponding Jakarta Line Package |
| --- | --- | --- |
| Servlet | `javax.servlet.*` | `jakarta.servlet.*` |
| Servlet/JSP | `javax.servlet.jsp.*` | `jakarta.servlet.jsp.*` |
| Bean Validation | `javax.validation.*` | `jakarta.validation.*` |
| Persistence (JPA) | `javax.persistence.*` | `jakarta.persistence.*` |
| Faces/JSF | `javax.faces.*` | `jakarta.faces.*` |
| Expression Language | `javax.el.*` | `jakarta.el.*` |
| Jakarta CDI/Inject | `javax.inject.*` | `jakarta.inject.*` |
| Jakarta Transactions | `javax.transaction.*` | `jakarta.transaction.*` |
| Some Common Annotations | `javax.annotation.*` | `jakarta.annotation.*` |
| XML Binding (JAXB) | `javax.xml.bind.*` | `jakarta.xml.bind.*` |
| JSON Processing | `javax.json.*` | `jakarta.json.*` |

This is an **audit package map**. Only migrate the groups actually used by the application and confirmed supported by the target release; at times you must also swap artifacts, implementation APIs, annotations, and non-Java configurations.

The following `javax` packages normally belong to Java SE and **must remain unchanged**:

| Package | Example | Why Not Replace Mechanically? |
| --- | --- | --- |
| `javax.sql.*` | `javax.sql.DataSource` | Java SE JDBC API |
| `javax.crypto.*` | `javax.crypto.Cipher` | Java SE cryptography API |
| `javax.naming.*` | `javax.naming.InitialContext` | Java SE JNDI API |
| `javax.net.*` | `javax.net.ssl.SSLContext` | Java SE networking/TLS API |
| `javax.xml.parsers.*` | `DocumentBuilderFactory` | Java SE XML processing API |
| `javax.xml.namespace.*` | `QName` | Java SE XML API |
| `javax.annotation.processing.*` | `AbstractProcessor` | JDK annotation processing API |

Some closely named packages belong to two different groups: `javax.annotation.PostConstruct` from Java EE/Jakarta Annotations needs evaluation for migration, whereas `javax.annotation.processing.Processor` from the compiler remains intact. Base your decisions on **the API type and owning artifact**, not package prefixes alone.

## 3. Compatibility Gate: Deciding Whether You Can Upgrade Yet

For Spring Web Flow, moving to Jakarta is a decision across the **entire web stack**, because HTTP requests pass through the container, Spring MVC, `FlowHandlerMapping`, `FlowHandlerAdapter`, and `FlowExecutor`. Before changing dependencies, build a matrix:

| Component | Mandatory Question | Required Evidence |
| --- | --- | --- |
| Spring Web Flow | Does the target Web Flow support the chosen Spring Framework and Jakarta Servlet line? | Release notes, compatibility docs, artifacts, and APIs of the exact target release |
| Spring Framework | Which Java and Jakarta EE APIs does the planned Spring line require? | Spring system requirements and migration guide |
| Spring Boot (if used) | Which combination do the BOM/managed dependencies select? | Dependency management and release notes for the Boot line |
| Servlet container | Does the container use `javax.servlet` or `jakarta.servlet`? Do spec versions match? | Container documentation and real deployment target |
| Spring Security | Which APIs do filters, CSRF, authorization, and flow security use? | Matching migration/version docs |
| Validation | Are the API, implementation, and converters all on the Jakarta line? | Dependency tree, Bean Validation implementation, tests |
| JPA/Hibernate | Which namespace do entities/transactions/ORM use? | ORM/framework docs and persistence tests |
| JSF/Jakarta Faces | Do the Faces version and Web Flow adapter run together on this platform? | Faces docs, Web Flow integration docs, and hands-on verification |
| JVM/session | Are JDK/runtime, serializable state, and multi-node setup compatible? | Build output, deployment, session tests, and upgrade policy |

For instance, **Spring Framework 6 / Spring Boot 3** belongs to the Jakarta EE API generation; however, that **does not automatically prove** every Spring Web Flow version or every JSF plugin in the application runs on that platform. You must find **an officially supported Web Flow version or verified compatibility evidence**; otherwise, defer changing namespaces in production, stay on a supported stack, or evaluate alternatives.

A combination that "compiles when forcing versions" can still suffer binary linkage, resolver, or session failures at runtime. Compatibility must be verified across **APIs, classpath, and business flows**.

## 4. Inventory Source Code and Dependencies Before Editing

First, record the current state: JDK version, Spring Framework/Boot, Spring Web Flow, starters, servlet container, security/validation/JSF/JPA libraries, and deployment topology (WAR, embedded app, multi-node). Do not infer everything from `pom.xml` or `build.gradle`, because transitive dependencies or a BOM may select different versions.

You can locate code using relevant `javax` groups with `rg`:

```bash
rg -n 'javax\.(servlet|validation|persistence|faces|el|inject|transaction|annotation|xml\.bind)' src
```

The output is only a **candidate list**. For example, `javax.annotation.processing` belongs to Java SE and is outside the renaming scope.

With Maven:

```bash
mvn dependency:tree
```

With Gradle, in a project with a `runtimeClasspath` configuration:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-webflow --configuration runtimeClasspath
```

On Windows, use the matching `gradlew.bat` wrapper. These commands are audit examples for learners to run when performing an upgrade; the lesson itself does not require running them on the content module.

Beyond source files, inspect:

- Compiled JARs of filters, interceptors, authentication providers, view resolvers, JSF components, or custom Web Flow extensions.
- JSPs, TLDs/tag libraries, `web.xml`, Spring/flow XML, persistence, Hibernate, and validation configurations.
- Libraries transitively providing both `javax.servlet-api` and `jakarta.servlet-api`, or integrations supporting only one line.
- Whether the real runtime provides servlet/JSP/EL APIs or the application packages them itself.
- Serialized session data or data shared via Redis/database if flows persist executions.

**Do not search only source imports.** A third-party JAR whose source is not in the repository may still depend on `javax.servlet.Filter` in its bytecode and fail when deployed to a Jakarta container.

## 5. Build a Controlled Dependency Mapping Table

Once you have selected a Jakarta-compatible version combination, map existing dependencies to the new ecosystem. Common identifier examples:

| API/Component | Common Legacy Group | Jakarta Group to Verify |
| --- | --- | --- |
| Servlet API | `javax.servlet:javax.servlet-api` | `jakarta.servlet:jakarta.servlet-api` |
| Validation API | `javax.validation:validation-api` | `jakarta.validation:jakarta.validation-api` |
| Persistence API | `javax.persistence:javax.persistence-api` | `jakarta.persistence:jakarta.persistence-api` |
| Annotation API | `javax.annotation:javax.annotation-api` | `jakarta.annotation:jakarta.annotation-api` |
| Faces API | Legacy JSF artifacts under `javax.faces` | Jakarta Faces API/implementation of the target platform |
| JAXB API | `javax.xml.bind:jaxb-api` | `jakarta.xml.bind:jakarta.xml.bind-api` |

**Exact artifact names and versions must be confirmed against the target repository/docs**, especially for JSF implementations, validation providers, JPA, and JSP/tag libraries. Upgrading an API JAR while leaving an incompatible old implementation can trigger classloading errors at runtime.

A Maven example for a WAR application running on a container **verified to provide the Jakarta Servlet API**:

```xml
<dependency>
    <groupId>jakarta.servlet</groupId>
    <artifactId>jakarta.servlet-api</artifactId>
    <version>TARGET_SERVLET_API_VERSION</version>
    <scope>provided</scope>
</dependency>
```

`TARGET_SERVLET_API_VERSION` is a placeholder. If running Spring Boot with dependency management, do not override the Servlet API version outside the BOM without a clear technical reason. With an embedded container, packaging differs from a WAR deployed to an external container; `provided` may be inappropriate.

For Web Flow, the artifact is typically declared as `org.springframework.webflow:spring-webflow`; **do not guess** that an arbitrary new version is Jakarta-compatible. The target version must come from official documentation and testing of the exact deployment combination.

## 6. Migrate Java Code: Imports, Method Signatures, and Extensions

Application code interacting directly with the Servlet API needs updated imports and must align parent classes/interfaces with the same Jakarta generation.

Example of a Spring MVC `HandlerInterceptor`:

**Before upgrading, on a `javax` Servlet stack:**

```java
import javax.servlet.http.HttpServletRequest;
import javax.servlet.http.HttpServletResponse;
import org.springframework.web.servlet.HandlerInterceptor;

public class FlowRequestInterceptor implements HandlerInterceptor {
    @Override
    public boolean preHandle(HttpServletRequest request,
                             HttpServletResponse response,
                             Object handler) {
        return true;
    }
}
```

**After selecting a Jakarta-compatible Spring MVC stack:**

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.web.servlet.HandlerInterceptor;

public class FlowRequestInterceptor implements HandlerInterceptor {
    @Override
    public boolean preHandle(HttpServletRequest request,
                             HttpServletResponse response,
                             Object handler) {
        return true;
    }
}
```

The logic may be identical, but the overridden method in the target version uses **`jakarta.servlet` types**. Switching imports in a legacy app while Spring MVC still defines the method using `javax.servlet` causes `@Override` mismatches or other errors. Conversely, a filter JAR compiled against `javax.servlet.Filter` does not become a Jakarta Filter merely because caller code changed imports.

Areas to inspect carefully:

- Servlet `Filter`, `ServletContextListener`, request/session wrappers, and classes extending `HttpServlet`.
- Interceptors or adapters related to `FlowHandlerAdapter` and MVC request/response handling.
- Validators, JPA entities, listeners, exception handlers, and dependency injection annotations.
- Custom JSF components, phase listeners, converters, and navigation integrations.
- Libraries whose public APIs return or accept `javax.*` types.

Web Flow's internal packages like `org.springframework.webflow.*` and many Spring-defined interfaces **do not automatically rename** to `jakarta.spring.*`. Only update code according to APIs published in the **matching version**, never rename packages arbitrarily.

## 7. Flow XML and Spring XML Are Not Places to Replace Every javax

Spring Web Flow models states, events, transitions, and subflows in XML. Flow definition XML uses the **Spring Web Flow schema namespace**, not Java package namespaces:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow-2.0.xsd">

    <view-state id="shipping" view="checkout/shipping">
        <transition on="continue" to="review" />
    </view-state>

    <view-state id="review" view="checkout/review">
        <transition on="confirm" to="done" />
    </view-state>

    <end-state id="done" />
</flow>
```

**Do not replace** `http://www.springframework.org/schema/webflow` with an invented URL containing `jakarta`. Namespace and schema names should be verified against the target Web Flow documentation; upgrading the Servlet API does not automatically change flow XML structure.

Places in XML that may genuinely require updates:

1. **Java class names** in `class`, `bean`, or expressions if the app references classes that moved to another API.
2. Bean factories, adapters, listeners, and extension points replaced or removed across Spring/Web Flow versions.
3. MVC, Security, and view resolver configurations when the target framework line introduces new mechanisms.
4. `web.xml`, Jakarta Servlet schemas, and container-loaded listeners/filters if the app uses a deployment descriptor.
5. **Persistence/validation/JSF** schemas if required by target libraries.

Do not batch-replace `www.springframework.org/schema/...` URLs or Spring tag identifiers just because they contain "java" or "spring." They are distinct namespace/configuration contracts.

## 8. Migrating Forms, Validation, and Scope Data

Multi-step flows depend on model lifecycles and binding mechanisms. Moving to Jakarta can affect **Bean Validation** and view libraries, even though `flowScope`, `viewScope`, events, and transitions remain the Web Flow model.

### 8.1. Bean Validation

Example constraint declaration:

**Before:**

```java
import javax.validation.constraints.NotBlank;
import javax.validation.constraints.Positive;

public class ShippingForm {
    @NotBlank
    private String recipient;

    @Positive
    private Integer packageCount;

    // Getter/setter
}
```

**After, if the target validation line supports Jakarta:**

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Positive;

public class ShippingForm {
    @NotBlank
    private String recipient;

    @Positive
    private Integer packageCount;

    // Getter/setter
}
```

You must upgrade **both the Validation API and a compatible implementation**, then confirm that Web Flow invokes the validator on form submit. Changing the annotation package alone does not prove validation runs automatically; test invalid inputs, error messages, and properly blocked transitions.

### 8.2. JSP, Tag Libraries, and Jakarta Tags

If views use JSP/JSTL, besides Servlet you must verify **Jakarta Server Pages / Jakarta Tags** versions. With Jakarta Tags 3.0, the JSTL core taglib namespace typically uses:

```jsp
<%@ taglib prefix="c" uri="jakarta.tags.core" %>
```

In legacy JSP applications, you may see the URI:

```jsp
<%@ taglib prefix="c" uri="http://java.sun.com/jsp/jstl/core" %>
```

The exact migration depends on the chosen JSP/Jakarta Tags version and implementation; inspect the tag library, JARs, and container together. Spring's form taglib such as `http://www.springframework.org/tags/form` is a **Spring-specific URI** and must never be rewritten to `jakarta.tags.form`.

Example flow continuation forms still need proper URLs and events:

```jsp
<form method="post" action="${flowExecutionUrl}">
    <input name="recipient" />
    <button type="submit" name="_eventId_continue" value="1">
        Continue
    </button>
</form>
```

`flowExecutionUrl` must come from the rendered Web Flow view. After upgrading, verify the URL contains `execution`, the request reaches the right flow execution, and the binder populates `recipient` on the model. When swapping the JSP runtime, a form with valid HTML may still fail to render if TLDs/tag libraries are mismatched.

### 8.3. Flow Scope Is Not a Jakarta Namespace

`flowScope`, `viewScope`, `conversationScope`, and `requestScope` are Web Flow scope concepts. **Do not rename them** to `jakarta.flowScope` or similar variants. What needs testing is **how the runtime stores and restores data**, especially when the application context, session manager, and repository change.

If a user is in state `shipping` with execution key `e1s1` and transitions to `review`, verify that the model is preserved per prior policy, typed/validated values remain intact, and state is never shared across two executions.

## 9. JSF/Jakarta Faces: Treat as a Dedicated Integration Branch

Some legacy Spring Web Flow applications use JSF to render multi-step flows. In this case, migration involves not only Servlet, but also **Faces**, **Expression Language**, tag libraries, view technologies, component libraries, and the Web Flow/JSF adapter.

Example JSF Java package shift on the Jakarta Faces line:

```java
// On the legacy JSF API:
import javax.faces.context.FacesContext;

// On the corresponding Jakarta Faces API:
import jakarta.faces.context.FacesContext;
```

However, a custom JSF component compiled for the old line may still reference `javax.faces.*` in bytecode. If the JSF library, component library, and Web Flow integration are out of sync, the result can be classloading errors, EL errors, failure to restore views, or broken action handling.

Steps to follow when JSF is present:

1. Lock the supported Jakarta Faces, Servlet/JSP/EL, JDK, and container versions.
2. Confirm that the **target release's Spring Web Flow JSF integration** is compatible with that stack.
3. Update component/tag libraries and custom converters/validators according to their documentation.
4. Test view states, action events, navigation/subflows, postbacks, view restoration, and session timeouts.
5. If no supported combination exists, document the compatibility blocker explicitly and keep the current deployment while evaluating upgrade options.

Never treat a Java class importing `jakarta.faces.*` as proof that the Web Flow/JSF bridge works.

## 10. Security, Filters, and Sessions Must Be Upgraded Together

Spring Security typically relies on a filter chain. An old filter implementing `javax.servlet.Filter` cannot be registered as a Jakarta filter in the new runtime without a compatible version. When shifting stacks:

- Read the migration guide for the target **Spring Security** line; update filter chains, authentication/authorization, and CSRF configuration per actual APIs.
- Protect POST requests submitting `_eventId` in Web Flow. **An execution key does not replace a CSRF token** and does not prove authorization over an order.
- Confirm that sensitive states or actions continue enforcing backend authorization checks.
- Test session fixation, timeout, logout, and navigation when a user revisits a URL containing `execution` after the session expires.
- If using a reverse proxy/load balancer or multiple instances, verify session affinity or shared session storage per the real architecture.

**Rolling upgrade risk:** an active flow execution may sit in the HTTP session or repository holding serialized objects from the previous library/version. When a subsequent request lands on a new Jakarta node, the system may fail to deserialize stored classes, snapshots, or sessions. The `javax`/`jakarta` namespace change is one reason serialized state can become incompatible.

Do not promise that users can seamlessly continue open flows across a stack migration. For critical workflows, consider **draining active sessions/flows**, announcing maintenance windows, persisting business drafts independently when needed, and routing users to the target stack only once verified.

## 11. Detecting Errors Caused by Mixing javax/jakarta

The table below links symptoms to probable causes:

| Symptom | Where to Investigate | Example Action |
| --- | --- | --- |
| `ClassNotFoundException: javax.servlet...` on a Jakarta runtime | Legacy library still depends on `javax` Servlet | Identify the JAR invoking that class; upgrade or replace with a Jakarta build |
| `NoClassDefFoundError: jakarta.servlet...` | Runtime/container does not provide the matching Jakarta Servlet API | Check container, dependency scope, and classpath |
| `ClassCastException` across filters/listeners | `javax` and `jakarta` interfaces differ | Upgrade the entire corresponding chain |
| `NoSuchMethodError` | Modules compiled against different binary APIs | Inspect resolved versions and dependency mediation |
| `BeanCreationException` on MVC/Flow registry | Incompatible bean/adapter or dependency | Read the `Caused by` chain and related configuration |
| Form does not show validation | Differing API/implementation or validator wiring | Check annotations, provider, and flow validation callbacks |
| JSP/TLD/JSF view errors | Page runtime, taglibs, or component libraries out of sync | Align JSP/Jakarta Tags/Faces/EL with the target line |
| `NoSuchFlowExecutionException` between steps | Old session/repository/execution lost or cannot restore | Check sessions, keys, target node, and upgrade timing |

Remember that **a dependency tree containing both `javax.*` and `jakarta.*` does not automatically prove a bug**: valid Java SE APIs still carry `javax`. Precisely identify **which API type is loaded** and where interfaces from two generations collide.

When reading logs, trace from the outermost exception down to the deepest `Caused by`; check full class names, the JAR supplying the class, and runtime versions. Never just delete a JAR based on package prefix and hope the error goes away.

## 12. Verification-Gated Migration Strategy

Use these gates for controlled incremental execution:

```mermaid
flowchart TD
    A["Baseline: build, dependency tree, flow tests"] --> B{"Is a verified supported target combination available?"}
    B -->|No| C["Stop dependency changes; look up docs or support options"]
    B -->|Yes| D["Upgrade JDK/framework/container and APIs per plan"]
    D --> E["Migrate imports, filters, validators, JSP/JSF"]
    E --> F{"Build + ApplicationContext + flow registry PASS?"}
    F -->|No| G["Fix incompatibilities from logs; recheck resolved deps"]
    G --> F
    F -->|Yes| H["Regression test binding, navigation, security, session"]
    H --> I{"Does flow behavior meet acceptance criteria?"}
    I -->|No| J["Fix and re-run failed scenarios"]
    J --> H
    I -->|Yes| K["Deploy with monitoring and rollback"]
```

**Gate 1 — Compatibility:** every library owning Servlet/MVC/Web Flow/validation/JSF has a clear target version supported together on the same platform. If you do not yet know which Web Flow version runs on Jakarta, this gate has not passed.

**Gate 2 — Build/classpath:** the app compiles and runs with resolved runtime dependencies; no duplicate APIs cause linkage failures. Packaged WAR/JAR structure matches container expectations.

**Gate 3 — Web Flow startup:** the application initializes the registry, `FlowExecutor`, and MVC integration; XMLs parse and all flow IDs are found.

**Gate 4 — Behavior:** test multi-step journeys, events, binding/validation, view rendering, subflows, transactions, security, and sessions.

**Gate 5 — Deployment:** have a plan for in-flight flows, error monitoring, and reverting to the old artifact. If database schema changes are included, maintain a separate compatible data/recovery plan; binary rollback does not automatically roll back data.

## 13. Test Matrix for Spring Web Flow After Jakarta Migration

Suppose the system has a `checkout` flow consisting of `cart → shipping → review → completed`. Testing must go beyond "the home page returns HTTP 200."

| Scenario | Input / Action | Outcome to Confirm |
| --- | --- | --- |
| Flow initialization | GET checkout start URL | Flow is registered and opens at `cart` |
| Continuation event | Submit `_eventId_continue` to `flowExecutionUrl` | Resumes the right execution and transitions state as designed |
| Valid binding | Submit valid name/date/quantity | Model holds properly typed data and preserves it across states |
| Invalid binding | Submit unconvertible values | Retains form, shows errors, does not persist an order |
| Validation | Leave required field blank or submit invalid business values | Cannot advance past the step while invalid |
| Back/Refresh | Go back to prior view; refresh mid-flow | Behaves per the chosen snapshot/repository policy |
| Session timeout | Reuse URL with execution key after timeout | Shows safe recovery path; creates no unintended transactions |
| Multiple tabs | Open two independent flows and enter two datasets | `flowScope`/session models do not bleed across tabs |
| Security | Unauthorized user submits POST/event | Rejected per security policy; CSRF still enforced |
| JSF if used | Postbacks, converters, and view restoration | JSF screens continue navigating cleanly |
| Persistence | Confirm order and retry request | No duplicate order created; transaction and result stay consistent |
| Multi-node | Switch nodes under real session strategy | Flow resumes or falls back safely according to policy |

Test both the **view layer and backend**. For instance, a form may render normally while the Bean Validation provider failed to initialize; only when invalid data is submitted do you catch that the flow skipped validation.

## 14. Sample Migration Record for Review

Documenting decisions in a brief record avoids hard-to-trace namespace edits:

```text
Topic: Migrate Spring Web Flow application from javax to Jakarta

Current baseline:
  Spring Web Flow: [resolved version]
  Spring Framework/Boot: [resolved version]
  Java, Servlet container: [actual versions]
  Security, Validation, JPA, JSF: [list active types]

Verified target:
  Java + Framework + Boot (if any): [versions]
  Web Flow: [version supporting target stack]
  Jakarta Servlet/container: [versions]
  Supporting integrations: [versions]
  Release notes/migration guides: [URL + lookup date]

Code groups to update:
  - Servlet filters/interceptors
  - Bean Validation/API/provider
  - JPA/transactions (if used)
  - JSP/Jakarta Tags or JSF/Jakarta Faces
  - XML/config/integration APIs per target docs

Evidence:
  - Dependency tree: PASS/FAIL
  - Compile + ApplicationContext: PASS/FAIL
  - Registry/FlowExecutor/MVC mapping: PASS/FAIL
  - Binding/validation/navigation/subflows: PASS/FAIL
  - Security/session/multi-node: PASS/FAIL

Rollout strategy: [session drain/blue-green/other]
Rollback: [artifact, config, data, and trigger conditions]
Unverified items: [list explicitly or none]
Decision: [approved / needs follow-up / on hold]
```

In particular, explicitly state whether **legacy stack execution/session snapshots are carried forward or terminated**. Failing to check live session data can make an upgrade look successful in smoke tests while breaking users who already had forms open.

## 15. Hands-On Exercise: Diagnose a Broken Upgrade

An application has the following setup:

- Source code was just changed from `javax.servlet.http.HttpServletRequest` to `jakarta.servlet.http.HttpServletRequest`.
- Runtime uses a container supporting Jakarta Servlet.
- The project still packages a third-party filter JAR compiled against `javax.servlet.Filter`.
- The checkout form still uses Spring Web Flow, `flowScope`, and submits `_eventId_continue`.

After deployment, the application fails while registering filters; the team proposes adding `javax.servlet-api` to the WAR to "supply the missing classes."

**Questions:**

1. Why will adding the `javax.servlet` API not solve compatibility?
2. What must change for the filter and related dependencies?
3. Can you conclude that the target Spring Web Flow runs fine once the filter is fixed?
4. List four critical flow tests after the application starts.
5. If active sessions contain serialized flow executions from the old version, what must be considered during rollout?

**Solution Hints:**

1. `javax.servlet.Filter` and `jakarta.servlet.Filter` are two distinct interfaces. Adding the old API JAR only lets the JVM load the class; it does not turn the legacy filter into an object compatible with a Jakarta filter chain.
2. You need a filter version built for Jakarta (or a replacement library), while also checking the security chain, servlet API/container, and related transitive dependencies.
3. No. You still must verify that the **Spring Web Flow, Spring MVC, validation, and view integration versions** are supported on the target stack and actually test them.
4. Test opening `checkout`, submitting events with valid model binding, submitting invalid inputs to verify validation, and testing Back/Refresh/session timeout for resume/recovery; add security/JSF checks if used.
5. Do not assume sessions/snapshots can be deserialized or resumed across the two API generations. Establish a drain/fallback strategy, measure user impact, and prepare a suitable rollback before shifting traffic.

**Key point:** Migrating `javax` to `jakarta` means **upgrading the entire API/runtime ecosystem**, not just changing Java imports. For Spring Web Flow, the right decision starts with a verified supported version combination, followed by migrating active integrations and testing the full lifecycle of a flow: initialization, bind/validate, events/transitions, resumption via execution keys, security, and recovery when sessions fail.
