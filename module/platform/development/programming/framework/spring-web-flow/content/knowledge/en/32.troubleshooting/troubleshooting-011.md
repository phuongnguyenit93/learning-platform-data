# javax/Jakarta Dependency Errors and Incompatible Libraries

A Spring Web Flow application can compile cleanly yet fail at startup, when opening the first screen, or when submitting a form. If the stack trace contains `javax.servlet`, `jakarta.servlet`, `NoSuchMethodError`, or `LinkageError`, the cause likely sits in the dependency set and runtime environment—even before the engine processes states and transitions.

Belonging to the **Troubleshooting** chapter of the **SPRING_WEB_FLOW** module, this lesson helps identify the exact conflict type, trace dependencies, and select a consistent version set so multi-step journeys, binding, validation, scopes, Spring MVC integration, and tests all run on one coherent platform.

## 1. Understand the `javax` vs. `jakarta` Boundary

Many Java EE APIs moved packages from `javax.*` to `jakarta.*` starting with Jakarta EE 9. At the web layer, these two are completely distinct Java types:

```java
javax.servlet.http.HttpServletRequest
jakarta.servlet.http.HttpServletRequest
```

Sharing the same short class name creates zero type compatibility. A filter or adapter compiled against `javax.servlet` does not magically become a `jakarta.servlet` component simply because both API JARs sit on the runtime classpath.

Tomcat documents this namespace shift as a binary-incompatible change requiring applications to recompile against the new API when moving generations. See the [Tomcat 9 to Tomcat 10 Migration Guide](https://tomcat.apache.org/migration-10.html).

### Do Not Replace Every `javax` with `jakarta`

Several `javax` packages remain part of Java SE, for example:

```java
import javax.sql.DataSource;
import javax.crypto.Cipher;
import javax.naming.InitialContext;
import javax.xml.parsers.DocumentBuilderFactory;
```

They are not evidence of legacy Servlet usage. Blindly running a search-and-replace from `javax.` to `jakarta.` across the entire codebase breaks perfectly valid imports.

Classify each API individually: Servlet, Persistence, Validation, Faces, EL, and other Java EE specs follow their own upgrade paths, while Java SE or standalone libraries must be evaluated by their own APIs.

Nor should you infer the namespace solely from a `jakarta` group ID. During transition releases, some artifacts published under Jakarta coordinates still used `javax` packages. Inspect the actual version and classes inside the JAR.

## 2. Choose One Consistent Platform Generation

Spring Web Flow lines align with distinct baselines:

| Spring Web Flow Line | Corresponding Spring Baseline | Web Namespace | Diagnostic Implication |
| --- | --- | --- | --- |
| 2.5.x | Spring Framework 5 line | `javax.servlet` | Do not pair directly with a Jakarta-Servlet-only container |
| 3.0.x | Spring Framework 6 line | `jakarta.servlet` | Upgrade integration libraries and app code to the matching Jakarta generation |
| 4.0.x | Spring Framework 7.0 baseline | `jakarta.servlet`, Servlet 6.1 | Even within Jakarta, API level and container level must still match |

This generation map narrows triage; it does not promise every arbitrary patch within a row has been jointly tested. Pick concrete versions per the documentation and dependency requirements of your release.

[Spring Web Flow 2.5 documentation](https://docs.spring.io/spring-webflow/docs/2.5.0.RELEASE/reference/html/whatsnew.html) covers upgrading to Spring Framework 5. The [Spring Web Flow 3.0.0 release announcement](https://spring.io/blog/2023/07/13/spring-web-flow-3-0-0-released/) targets Spring Framework 6 and Jakarta EE compatibility. The [Spring Web Flow 4.0 baseline](https://docs.spring.io/spring-webflow/docs/current/reference/index.html) specifies Java 17+, Spring Framework 7.0, and Servlet 6.1.

Spring Framework 6 also requires Java 17+ and Jakarta EE 9+; swapping dependencies while leaving the actual JVM too old still fails. See [Spring Framework 6.0 Release Notes](https://github.com/spring-projects/spring-framework/wiki/Spring-Framework-6.0-Release-Notes).

### Same Namespace Container Is Not Always New Enough

| Tomcat Line | Servlet API | Namespace |
| --- | --- | --- |
| 9.0.x | 4.0 | `javax.servlet` |
| 10.1.x | 6.0 | `jakarta.servlet` |
| 11.0.x | 6.1 | `jakarta.servlet` |

This specification table is published at [Apache Tomcat: Which Version?](https://tomcat.apache.org/whichversion.html). For example, a stack requiring Servlet 6.1 is not satisfied merely because the container provides `jakarta.servlet` at version 6.0.

When using Spring Boot, also account for the Boot-managed Spring baseline and embedded container. Web Flow must still be chosen to match that baseline; do not assume bumping Web Flow alone upgrades every related component in sync.

## 3. Classify the Error Message Before Editing Dependencies

| Symptom | First Investigation Direction |
| --- | --- |
| `package javax.servlet... does not exist` at compile time | Source or generated code still uses legacy API against a Jakarta compile classpath |
| `package jakarta.servlet... does not exist` at compile time | Missing compile API or app is still on a `javax` baseline |
| `ClassNotFoundException` | A component attempted to load a class name absent from the target classloader |
| `NoClassDefFoundError: javax/servlet/...` | Bytecode references `javax` API, while runtime does not supply that exact type |
| `NoClassDefFoundError: jakarta/servlet/...` | Check runtime API, container, dependency scope, and calling library JAR |
| `NoSuchMethodError` | Class was found, yet the loaded version lacks the method expected by bytecode |
| `AbstractMethodError` | Implementation does not satisfy the API contract used at runtime |
| `ClassCastException` or loader constraint violation | Check both namespaces and duplicate classloaders/JARs |
| `UnsupportedClassVersionError` | Running JVM cannot read the class bytecode version |

`NoSuchMethodError` is a binary linkage error, not a typo in a flow expression method name. The JVM contract is documented at [Java SE API: NoSuchMethodError](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/NoSuchMethodError.html).

However, do not chalk up every `NoClassDefFoundError` to a "missing JAR". If the message says `Could not initialize class`, look for an earlier static initialization failure, typically wrapped in `ExceptionInInitializerError` with its root cause.

### Read Stack Traces Along the Cause Chain

Suppose an abbreviated log shows:

```text
BeanCreationException: failed to instantiate web integration bean
  caused by: NoClassDefFoundError: javax/servlet/http/HttpServletRequest
```

The outermost bean name locates where the failure surfaced; the missing class in the inner cause identifies the required binary contract. In a Jakarta runtime, the next question is: **which JAR was still compiled against `javax.servlet`?**

Never edit `flow.xml` just because the failing bean relates to Web Flow. When an underlying platform class fails to load, changing `view-state`, events, or transitions rarely touches the root cause.

## 4. Gather Evidence Across Four Layers

Before altering versions, capture four sets of facts:

1. **Runtime:** actual JVM running the process, container version, and JAR/WAR deployment mode.
2. **Resolved dependencies:** versions selected by Maven/Gradle, including transitive pulls and overrides.
3. **Packaged artifact:** which JARs actually sit inside the deployment bundle.
4. **Loaded classes:** classloader and source location of the suspect class.

These four layers can diverge. An IDE running JDK 21 does not prove the server process runs JDK 21. A clean dependency tree does not prove the application server's shared `lib` directory is free of an old Spring JAR.

Useful diagnostic record:

```text
Symptom: opening flow fails before rendering view
Root cause: missing javax.servlet.http.HttpServletRequest
Runtime JVM: version read from the running process
Container: actual name and version
Spring Web Flow: resolved version and actual JAR
Spring Framework: spring-core, spring-context, spring-webmvc...
Suspect library: artifact and dependency path pulling it in
```

Do not write only "upgraded to Jakarta". Keep notes concrete enough for another engineer to reproduce and verify.

## 5. Trace Dependencies with Maven or Gradle

The commands below illustrate PowerShell diagnostics inside the application project. Pick the set matching your project's build tool; you do not need both.

### Maven

```powershell
.\mvnw.cmd dependency:tree

.\mvnw.cmd dependency:tree "-Dincludes=org.springframework:*,org.springframework.webflow:*,javax.servlet:*,jakarta.servlet:*" -Dverbose

.\mvnw.cmd help:effective-pom
```

The full tree reveals transitive pull paths; the filtered tree focuses on Spring and Servlet. Effective POM reveals which dependency management or profile governs versions.

The Maven Dependency Plugin provides `dependency:tree` and filtering options; see [dependency:tree documentation](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html).

Do not overlook adjacent libraries when failures hit views or validation: `spring-faces`, JSF implementations, JSP/JSTL, EL, Bean Validation, ORM, layout libraries, and security filters. The sample filter above does not list all of them.

### Gradle

```powershell
.\gradlew.bat dependencies --configuration runtimeClasspath

.\gradlew.bat dependencyInsight --dependency spring-webflow --configuration runtimeClasspath

.\gradlew.bat dependencyInsight --dependency spring-webmvc --configuration runtimeClasspath

.\gradlew.bat dependencyInsight --dependency servlet-api --configuration runtimeClasspath
```

If failures happen only in tests, also inspect `testRuntimeClasspath`. If compilation fails yet runtime reports missing Servlet APIs, check `compileClasspath` and corresponding `compileOnly` dependencies.

In multi-module projects, qualify the task path to the right module, e.g., `:web:dependencyInsight`. Never inspect the classpath of a module that is not even packaged into the failing application.

Gradle distinguishes requested dependencies from selected versions and selection reasons; `dependencyInsight` traces constraints, platforms, and resolution rules. See [Viewing Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html).

### What to Look For in the Output

- Spring Framework modules spanning multiple lines or accidentally skewed in versions.
- `spring-webflow`, `spring-binding`, and `spring-faces` mixed across release lines.
- Legacy integration libraries pulling Spring 5 or referencing `javax.servlet` into a Spring 6/7 app.
- Both Servlet API families appearing together without deliberate isolation.
- Direct dependencies overriding versions managed by a BOM or platform.
- Test scope diverging from runtime scope, causing tests to load a different API set.

A dependency tree with single resolved versions can still be incompatible: the build tool picking one version does not mean every library was compiled against that version's API.

## 6. Inspect the Deployment Package and Runtime Class Origins

For a WAR, inspect JARs inside `WEB-INF/lib` plus shared container libraries. For an executable JAR, inspect nested libraries per the framework/build plugin packaging layout.

Example artifact listing (substitute your real artifact path):

```powershell
jar tf .\target\learning-web.war
```

Maven/Gradle trees do not show JARs placed outside the artifact by operators. Conversely, a library present in the compile tree may be marked `provided` and omitted from the WAR.

### Print the Origin of Loaded Classes

You can use a temporary Java utility in a diagnostic environment to inspect class origins:

```java
import java.net.URL;
import java.security.CodeSource;
import java.util.Enumeration;

public final class ClasspathProbe {
    public static void showOrigin(Class<?> type) throws Exception {
        CodeSource source = type.getProtectionDomain().getCodeSource();
        Package metadata = type.getPackage();

        System.out.println("class=" + type.getName());
        System.out.println("loader=" + type.getClassLoader());
        System.out.println("origin="
                + (source == null ? "unknown" : source.getLocation()));
        System.out.println("version="
                + (metadata == null ? null : metadata.getImplementationVersion()));

        String resource = type.getName().replace('.', '/') + ".class";
        ClassLoader loader = type.getClassLoader();
        Enumeration<URL> candidates = loader == null
                ? ClassLoader.getSystemResources(resource)
                : loader.getResources(resource);

        while (candidates.hasMoreElements()) {
            System.out.println("candidate=" + candidates.nextElement());
        }
    }
}
```

Example classes worth inspecting in a Jakarta app that already loads them:

```java
ClasspathProbe.showOrigin(
        org.springframework.webflow.mvc.servlet.FlowHandlerAdapter.class);
ClasspathProbe.showOrigin(
        org.springframework.web.servlet.DispatcherServlet.class);
ClasspathProbe.showOrigin(
        jakarta.servlet.http.HttpServletRequest.class);
```

The last call applies only to a Jakarta-based codebase. On a `javax` application, pick the Servlet class matching that app's namespace; never add the opposing API just to make a diagnostic helper compile.

Version metadata can be `null`; that alone is not an error. Multiple candidate resources signal a conflict worth investigating, while `origin` and classloader reveal which class actually won. When a class fails to load at all, inspect stack traces, JAR contents, or bytecode tools instead of expecting this helper to run.

Avoid exposing a diagnostic probe as a public HTTP endpoint; collect these details in logs or controlled diagnostic sessions.

## 7. Typical Scenarios in Spring Web Flow

### 7.1. Jakarta App Still Carrying a `javax` Integration Library

**Symptom:** initializing a filter, adapter, or view resolver fails with a missing `javax.servlet` class.

**Evidence to find:** the calling library in the stack trace still targets `javax`, while the container provides only Jakarta Servlet.

**Fix direction:** upgrade or replace the integration library with a Jakarta-compatible release alongside matching Web Flow and Spring generations. If a critical library lacks a compatible release, decide on upgrade scope or component replacement; adding `javax.servlet-api` does not convert an old implementation into a Jakarta implementation.

Not every older Java library needs a namespace change. Only components depending on migrated EE APIs or incompatible Spring APIs fall inside the migration boundary.

### 7.2. `javax` WAR Deployed into a Jakarta Container

**Symptom:** servlets/filters fail to instantiate, type mismatch errors, or missing `javax.servlet`.

**Fix direction:** deploy the `javax` application onto a matching container, or upgrade both the app and its libraries together to Jakarta. Choose according to project goals; never "fix" this by copying multiple Servlet API JARs into `WEB-INF/lib`.

Tomcat offers a migration tool for certain scenarios, yet results still need verification against real dependencies and features. A package-renaming tool cannot solve a library calling Spring APIs that were removed or changed.

### 7.3. Both Jakarta, Yet Wrong Servlet API Level

**Symptom:** `jakarta.servlet` classes exist, yet method or implementation errors appear.

**Evidence to find:** code/libraries compiled against a higher API level than the container implements. For example, a Web Flow 4.0 stack requiring Servlet 6.1 running on a server providing only Servlet 6.0.

**Fix direction:** use a container meeting the baseline or align the stack to a line supported by the existing container. Swapping the API JAR alone does not upgrade the server implementation.

### 7.4. Mixed Spring Module Versions

**Symptom:** `NoSuchMethodError` in `org.springframework.*` when building the context, evaluating expressions, or rendering views.

**Evidence to find:** `spring-core`, `spring-beans`, `spring-context`, `spring-expression`, `spring-web`, and `spring-webmvc` are managed inconsistently; or the server has an older version outside the artifact.

**Fix direction:** use unified dependency management, remove unfounded overrides, and re-verify class origins. Never pick a random newer Spring JAR for each method error that pops up.

### 7.5. Startup Succeeds, Yet Validation or Views Break

**Symptom:** annotations are ignored, validation provider is missing, taglib/EL errors, or first-render failures.

**Investigation direction:** do the Validation API and implementation share the same generation; do model annotations use `javax.validation` or `jakarta.validation`; do view libraries, JSP/JSTL, EL, and filters fit the runtime?

Having the API on the classpath does not mean an implementation provider is present. Conversely, adding a provider while leaving annotations from the other API namespace fails to give validators the expected metadata.

For JSF, also check `spring-faces` and the matching Faces implementation. For a pure Spring MVC app, do not add `spring-faces` as a cure-all for view errors.

Upgrading to Web Flow 3.0 can also require replacing legacy layout technologies; the release notes mention dropping Tiles from samples because it had not migrated to Jakarta. That shows migration can go beyond swapping imports. See [Spring Web Flow 3.0.0 Released](https://spring.io/blog/2023/07/13/spring-web-flow-3-0-0-released/).

## 8. Manage Dependencies from a Single Source of Truth

When using Spring Boot, prefer your chosen Boot line's dependency management and override only with clear requirements and compatibility evidence. Boot's migration guide likewise stresses auditing dependency coordinates and packages during the Jakarta move; see [Spring Boot 3.0 Migration Guide](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-3.0-Migration-Guide).

Without Boot, use the Spring Framework BOM to align Spring Framework modules, then pick a compatible Web Flow release separately. The Spring Framework BOM does not automatically govern every Web Flow module or third-party library.

The Gradle Kotlin DSL snippet below illustrates the mechanism without pinning specific version numbers:

```kotlin
val springFrameworkVersion: String by project
val springWebflowVersion: String by project

dependencies {
    implementation(platform(
        "org.springframework:spring-framework-bom:$springFrameworkVersion"
    ))
    implementation("org.springframework:spring-webmvc")
    implementation(
        "org.springframework.webflow:spring-webflow:$springWebflowVersion"
    )
}
```

Both properties must be declared in your project's build configuration and chosen alongside your container/JDK. This is not advising identical version numbers for Spring Framework and Web Flow; the two projects follow independent release cycles and numbering.

### Servlet API Scope Depends on Deployment Model

- For a WAR deployed to an external container, Servlet API normally uses Maven `provided` or Gradle `compileOnly` because the container supplies the runtime implementation/API.
- For an embedded-server application, follow that packaging model's starter/plugin configuration and dependencies for a complete runtime.
- For tests, the test classpath must mirror the target baseline; Servlet mock libraries must also belong to the same generation.

Never apply a blanket "all Servlet dependencies must be `compileOnly`" rule across every packaging style. Ensure API and implementation ownership is clear with no stale version shadowing the right one.

### Exclusions and Force Rules Must Follow Root Cause

An exclusion removes an unwanted transitive dependency, yet it is safe only when the library pulling it in works with the replacement API. A library compiled against `javax.servlet` does not turn into a Jakarta library just because you excluded `javax.servlet-api`.

Similarly, `force` or resolution rules tidy up version reports without fixing bytecode that calls removed methods. After any override, verify actual runtime behavior and packaged artifacts.

## 9. Do Not Mistakenly Change Spring XML Namespaces

Java packages and configuration XML namespaces are separate concepts. When migrating an app to Jakarta, flow definitions continue using Spring Web Flow's own schema namespace:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
          https://www.springframework.org/schema/webflow/spring-webflow.xsd">
    <!-- flow states and transitions -->
</flow>
```

Never invent a `jakarta` URL to replace `springframework.org/schema/webflow`. By contrast, Servlet deployment descriptors or EE technology descriptors have their own versioned schema rules; follow their corresponding specifications.

Likewise, a "state not found" error after the application loaded cleanly is not automatically a Jakarta bug. Once classpath boundaries are verified clean, resume diagnosing flow IDs, resources, events, or views based on fresh evidence.

## 10. Repeatable Remediation Workflow

```text
Read root cause
        ↓
Identify required namespace, class, or method
        ↓
Record JVM + container + Spring/Web Flow line
        ↓
Trace dependencies and actual loaded class origins
        ↓
Select compatible baseline; fix dependencies, imports, and packaging
        ↓
Rebuild artifact and deploy that exact new artifact
        ↓
Verify startup, then exercise a representative journey
```

After editing declarations, rebuild from source and verify the process/container is not still serving a stale artifact. If the container holds shared libraries causing conflicts, fix that external location; cleaning the project build folder will not touch shared server libs.

Never start by wiping the entire Maven/Gradle cache. A corrupted cache is a separate hypothesis requiring evidence like bad checksums or download errors; it does not explain two incompatible API generations.

## 11. Post-Fix Verification

Clean startup is only step one; it does not cover classes loaded lazily during rendering, binding, or validation. Pick checks covering every changed area:

| Check | Purpose |
| --- | --- |
| Start context and Web Flow infrastructure | Confirm foundational beans load |
| Open flow and render first view | Verify adapter, resolver, and view engine |
| Submit valid form | Verify binding and main transitions |
| Submit malformed input and validation-failing data | Verify conversion, annotations, provider, and error messages |
| Navigate back and edit | Verify models/scopes across requests |
| Cancel and complete | Verify outcomes and post-flow MVC integration |
| Invoke subflows if present | Verify parent/child integration contracts |
| Run on target JAR/WAR layout and real container | Catch gaps between test classpath and runtime |

If DTO classes or serialized session data structures changed, old running executions may no longer restore cleanly. Review your deployment's session migration/recovery strategy; never assume old snapshots stay compatible across migrations.

Standalone flow tests may pass because they mock views and skip loading the full Servlet/view stack. Container or taglib errors therefore require integration testing at the right layer rather than re-running action unit tests.

## 12. Diagnostic Exercise

An application runs on Spring Framework 6 and Tomcat 10.1, yet after adding a legacy layout library, opening a flow fails with missing `javax.servlet.http.HttpServletRequest`.

Work through the diagnostic plan:

1. Separate the outermost failing bean from the inner missing-class cause.
2. Trace the dependency path pulling in the layout library and identify the namespace it requires.
3. Inspect the packaged artifact for unexpected legacy JARs.
4. Choose a Jakarta-compatible layout release or replace the component per your UI contract.
5. Re-test rendering, binding, validation, and flow completion.

Next consider a second scenario: upgrading to Web Flow 4.0 while keeping Tomcat 10.1. Both use Jakarta, yet the container's Servlet 6.0 falls short of this Web Flow line's Servlet 6.1 baseline. Always cross-check platform baselines before assuming all namespace issues are solved.

The core diagnostic rule is establishing **which library demands which API, which API is actually supplied, and which class was loaded**. Once those three answers align, dependency fixes are grounded in evidence and your Spring Web Flow journey runs on a verified platform.
