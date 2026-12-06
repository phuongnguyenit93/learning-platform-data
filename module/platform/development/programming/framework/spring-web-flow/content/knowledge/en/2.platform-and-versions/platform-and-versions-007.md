# Inspecting Transitive Dependencies and Version Conflicts

## 1. Why Must Transitive Dependencies Be Checked?

A **Spring Web Flow** (**SPRING_WEB_FLOW**) application does not run on the single **spring-webflow** JAR alone. The framework uses Spring Framework, Spring Binding, Spring MVC, and may integrate Spring Security, Jakarta Faces, a validation provider, logging, and many other libraries. Libraries pulled in by your direct dependencies are called **transitive dependencies**.

For example, the application declares Spring Web Flow, whose metadata in turn requires other Spring modules. Another starter or adapter in the project might also request those same modules at a different version. The build tool must resolve the entire graph to build the final classpath.

The issue is not merely "having two versions in the build file". What you need to determine is:

- Which dependency introduces the artifact into the graph?
- How many paths lead to that same artifact?
- Which version is actually selected on the compile classpath and runtime classpath?
- Which rule caused the build tool to choose that version?
- Is the selected version compatible with the running Spring Web Flow, Spring Framework, Spring Security, Java, and Servlet container?
- Was any artifact dropped from the classpath due to scope, optional dependency, or exclusion?

> **Principle:** Inspect the resolved dependency graph, trace the paths introducing conflicting versions into your project, and verify the actual classpath. Only then choose version management, constraints, or exclusions.

This lesson belongs to the **Platform and Versions** chapter of the **SPRING_WEB_FLOW** module. The module teaches modeling multi-step journeys through states, events, transitions, and subflows; practicing form binding, validation, scopes/sessions, Spring MVC integration, testing, and error recovery. A clean dependency graph ensures all of those pieces share the same set of APIs at compile time and runtime.

### Learning Objectives

After this lesson, you will be able to:

1. Explain direct dependencies, transitive dependencies, and the dependency graph.
2. Distinguish requested versions from versions actually selected by the build tool.
3. Understand Maven mediation rules and Gradle conflict resolution.
4. Use Maven's dependency tree, Gradle's `dependencies`, and `dependencyInsight`.
5. Manage versions with BOMs, `dependencyManagement`, platforms, and constraints.
6. Determine when to use a direct dependency, an exclusion, or a version constraint.
7. Verify compatibility among Spring Web Flow, Spring Framework, Spring Security, Java, and Jakarta APIs.
8. Diagnose compile/runtime failures caused by missing classes, incompatible APIs, or mixed classpaths.

## 2. Direct Dependencies, Transitive Dependencies, and Artifact Coordinates

A dependency declared directly in `pom.xml` or `build.gradle(.kts)` is a **direct dependency**. A dependency declared in that library's own metadata is a **transitive dependency** for your application.

Example:

```text
application
├── spring-webflow
│   ├── spring-binding
│   ├── spring-core
│   ├── spring-context
│   └── spring-webmvc
└── reporting-starter
    └── spring-core
```

This diagram only illustrates relationships; actual edges and versions must come from the metadata of the exact release in use. `spring-core` can enter through multiple branches. The build tool must decide which version enters the classpath configuration.

### 2.1. Dependency Coordinates

In Maven, an artifact is typically identified by:

```text
groupId : artifactId : type : classifier : version
```

In Gradle, the common notation is:

```text
group:name:version
```

Spring Web Flow example:

```text
org.springframework.webflow:spring-webflow:4.0.2
```

Do not look only at `artifactId` or JAR filenames. Two artifacts with different `groupId`s can contain identically named classes; conversely, a single library may be split into multiple modules whose versions must stay aligned.

### 2.2. Declared Version vs. Resolved Version

Suppose:

- The application declares `spring-webflow:4.0.2`.
- Another library pulls in `spring-core:6.2.19`.
- Spring Web Flow 4.0.2 was released alongside Spring Framework 7.0.11 dependencies.

In the build file, you may not have declared `spring-core` directly. Even so, the dependency graph must pick one version for `spring-core`. The selected version is what determines which APIs appear on the classpath.

Distinguish three concepts:

| Concept | Meaning |
| --- | --- |
| Requested version | Version requested by a dependency in metadata or the build file |
| Selected/resolved version | Version chosen by the build tool after applying mediation, constraints, BOMs, and rules |
| Packaged/runtime version | JAR actually packaged into the application or loaded by the container classloader |

These three values can differ. Reading the build file only shows requests; dependency reports and packaged artifacts show the actual result.

## 3. Spring Web Flow Versions and Compatible Dependency Sets

Do not mix Spring modules arbitrarily just because they share similar names. Spring Web Flow maintains release trains aligned with generations of Spring Framework and Jakarta APIs.

| Spring Web Flow | Primary platform | Key release milestones |
| --- | --- | --- |
| 2.5.x | Java 8/Spring Framework 5 and legacy Java EE generation | 2.5.x docs specify Java 8+ and Spring 5.0+ |
| 3.0.x | Java 17+, Spring Framework 6, Jakarta EE | 3.0.2 docs specify Java 17+ and Spring Framework 6.0+ |
| 4.0.x | Spring Framework 7 and newer Jakarta EE generation | Release 4.0.0 moves baseline to Spring 7/Jakarta EE 11; verify requirements of the active patch release |

As of November 25, 2026, project release notes record:

| Spring Web Flow | Spring Framework upgraded in release | Spring Security upgraded in release |
| --- | --- | --- |
| 3.0.2 | 6.2.19 | 6.5.11 |
| 4.0.2 | 7.0.11 | 7.0.9 |

This is dependency upgrade info from release notes, useful for identifying release trains. It does not replace reading requirements, BOMs, and compatibility notes for the whole application. An app may also depend on Spring Boot, Spring Security, Jakarta Servlet, Jakarta Faces, a validation provider, and the container; all must align.

### 3.1. Choosing the Right Release Train

- Applications on Spring Framework 6/Jakarta EE 10 typically evaluate Web Flow 3.0.x and check the right patch version.
- Applications upgrading to Spring Framework 7/Jakarta EE 11 need to evaluate Web Flow 4.0.x.
- Legacy applications on Spring 5/Java EE cannot merely change the Web Flow version to 3.x or 4.x while skipping migration to Jakarta.
- Do not use Web Flow 4.x to force an app still running Spring Framework 6 to keep working.
- Do not keep Web Flow 2.5.x and swap only `spring-core` and `spring-webmvc` to Spring 6/7 without a supported migration plan.

### 3.2. Module Groups That Must Stay Aligned

| Group | Common artifacts | What to check |
| --- | --- | --- |
| Spring Web Flow | `spring-webflow`, `spring-binding` | Same Web Flow release train |
| Spring Framework | `spring-core`, `spring-beans`, `spring-context`, `spring-expression`, `spring-web`, `spring-webmvc` | Framework modules should be managed at the same version |
| Spring Security | `spring-security-core`, `spring-security-web`, `spring-security-config` | Same Security release train and compatible with Spring Framework |
| Spring Faces (if using JSF) | `spring-faces` | Same Web Flow release; compatible with Jakarta Faces implementation |
| Servlet/Jakarta | `jakarta.servlet-api`, Jakarta EE APIs | API version matches container; proper scope |
| Logging | `slf4j-api`, Logback or Log4j2 bridge/provider | Avoid multiple providers or circular bridges |
| Validation | Jakarta Validation API, Hibernate Validator | API and provider from the same Jakarta generation |

You do not need to declare every artifact in this table as a direct dependency. Declare directly the APIs used by your application source code, while internal modules are managed via BOMs/compatible metadata.

## 4. Dependency Scope and the Actual Classpath

A dependency may appear on the compile classpath without being on the runtime classpath, or exist only for tests. Thus, "the build compiled" does not prove the deployed app will run.

### 4.1. Maven Scopes

| Scope | Compile classpath | Runtime classpath | Test classpath | Notes |
| --- | --- | --- | --- | --- |
| compile | Yes | Yes | Yes | Default, propagated to dependent projects |
| provided | Yes | No per Maven runtime classpath | Yes | Expected to be supplied by container/JDK |
| runtime | No | Yes | Yes | Needed only at execution |
| test | No | No | Yes | Used only for tests |
| system | Yes | Yes | Yes | Points to a local JAR; hard to reproduce |
| import | Not a runtime scope | No | No | Used for POM BOMs in `dependencyManagement` |

For example, the Servlet API usually uses `provided` scope in a WAR if the container supplies that API. Setting the wrong scope can let compilation pass while missing classes at runtime, or package an unwanted container API inside the WAR.

### 4.2. Gradle Configurations

With the Java plugin, common configurations to inspect are:

| Configuration | Purpose |
| --- | --- |
| `compileClasspath` | Classpath for compiling main source |
| `runtimeClasspath` | Classpath for running the application |
| `testCompileClasspath` | Classpath for compiling tests |
| `testRuntimeClasspath` | Classpath for running tests |
| `annotationProcessor` | Processors during compilation |
| `buildscript classpath` | Plugin/build logic, not application runtime |

Do not inspect only `compileClasspath`. A conflict can surface exclusively on `runtimeClasspath` or `testRuntimeClasspath`.

### 4.3. Container-Provided JARs

In a WAR application, some APIs are provided by the container. Packaging a Servlet API in `WEB-INF/lib` while a different version is supplied by the container can cause the classloader to load the wrong classes. Check:

- Scope of the Servlet/Jakarta API.
- List of JARs inside `WEB-INF/lib`.
- Shared libraries on the application server.
- Servlet/Jakarta version supported by the container.
- Container classloader delegation policy if customized.

## 5. Maven Mediation: Why Is a Particular Version Selected?

Maven uses the **nearest definition** rule to mediate dependency versions. It chooses the version of an artifact closest to the project in the dependency tree. If two versions sit at equal depth, the declaration appearing first wins.

Example:

```text
application
├── webflow-adapter
│   └── spring-core:6.2.19
└── legacy-integration
    └── utility
        └── spring-core:6.1.14
```

In this example, `spring-core:6.2.19` is closer to the project, so Maven selects it via nearest definition.

If two branches share the same depth, declaration order in the POM can determine the selected version. Hence, you cannot assume "Maven always picks the highest version". This is an important difference from Gradle's default resolution behavior.

### 5.1. Direct Dependencies Can Override Transitive Dependencies

If the application directly declares:

```xml
<dependency>
    <groupId>org.springframework</groupId>
    <artifactId>spring-core</artifactId>
    <version>7.0.11</version>
</dependency>
```

a direct dependency at depth 1 can win over a version pulled in at greater depth. However, adding direct declarations merely to "force the build to pass" can yield a mismatched Spring suite if other modules remain on older versions.

### 5.2. `dependencyManagement` Manages Versions Without Adding Dependencies

Example:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework</groupId>
            <artifactId>spring-core</artifactId>
            <version>7.0.11</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

`dependencyManagement` only dictates version/scope/exclusions when that artifact is declared or appears in the graph. It does not add `spring-core` to the project on its own.

In Spring Boot applications, the BOM typically manages the entire Spring Framework suite and many related libraries. Let a suitable BOM act as the central version source instead of scattering ad-hoc version overrides.

## 6. Inspecting the Dependency Tree with Maven

First command to run when suspecting a conflict:

```bash
mvn dependency:tree
```

This prints the dependency tree resolved by Maven for the current project.

### 6.1. Showing Nodes Omitted During Mediation

```bash
mvn dependency:tree -Dverbose
```

`-Dverbose` reveals dependency nodes omitted due to conflicts or resolution rules. This is helpful when the default tree hides paths requesting different versions.

### 6.2. Filtering Spring Groups

```bash
mvn dependency:tree -Dverbose -Dincludes=org.springframework:*,org.springframework.security:*,org.springframework.webflow:*
```

You can also filter a single artifact:

```bash
mvn dependency:tree -Dverbose -Dincludes=org.springframework:spring-core
mvn dependency:tree -Dverbose -Dincludes=org.springframework:spring-webmvc
mvn dependency:tree -Dverbose -Dincludes=org.springframework.security:spring-security-core
```

Read the output with three questions in mind:

1. Which direct dependency pulls in the artifact?
2. How many paths introduce that artifact into the graph?
3. Which version is selected and which versions are omitted?

In a multi-module project, run the command in the exact module to inspect or select the module using Maven reactor options. The parent aggregator's tree does not necessarily match the classpath of a specific web module.

### 6.3. Inspecting the POM After Parent/BOM/Profile Inheritance

```bash
mvn help:effective-pom -Doutput=target/effective-pom.xml
```

Effective POM shows the configuration after Maven applies parent POMs, properties, dependency management, and active profiles. Use it when `pom.xml` specifies no direct version yet a version appears in resolution results.

### 6.4. Analyzing Declared Dependencies

```bash
mvn dependency:analyze
mvn dependency:analyze-dep-mgt
```

- `dependency:analyze` helps spot dependencies used by bytecode without direct declaration or declared dependencies unused by bytecode.
- `dependency:analyze-dep-mgt` finds mismatches between dependency management and resolved dependencies.

These commands complement reading the tree; they do not prove binary API compatibility or test every runtime scenario.

## 7. Reading a Maven Dependency Tree in a Real Scenario

Suppose a project has two direct dependencies:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.webflow</groupId>
        <artifactId>spring-webflow</artifactId>
        <version>4.0.2</version>
    </dependency>

    <dependency>
        <groupId>com.example</groupId>
        <artifactId>legacy-reporting-adapter</artifactId>
        <version>2.4.0</version>
    </dependency>
</dependencies>
```

Suppose the tree shows `spring-webflow` pulling Spring Framework 7.x, while `legacy-reporting-adapter` pulls a Spring Framework 6.x module. This is a warning sign requiring investigation, though not yet proof that runtime will fail.

Proceed in order:

1. Identify the specific conflicting artifact, e.g., `spring-core` or `spring-webmvc`.
2. Check which adapter pulls in the 6.x version.
3. Check whether the adapter has a newer release supporting Spring 7.
4. Verify whether the adapter actually needs the old dependency or its metadata simply declares an old version.
5. Choose to upgrade the adapter, apply a suitable BOM, or apply a controlled exclusion.
6. Re-run the tree and check compile/runtime/test classpaths.

**Do not fix this by adding bulk direct dependencies for individual Spring modules.** If `spring-core`, `spring-beans`, `spring-context`, `spring-web`, and `spring-webmvc` drift out of sync, patching module by module can make the graph even harder to control.

## 8. Inspecting Dependency Graphs and Conflicts with Gradle

Gradle provides two key tasks:

- `dependencies`: prints the dependency tree per configuration.
- `dependencyInsight`: explains why a specific dependency version was chosen and where it came from.

### 8.1. Displaying the Runtime Classpath

```bash
./gradlew dependencies --configuration runtimeClasspath
```

To inspect test runtime:

```bash
./gradlew dependencies --configuration testRuntimeClasspath
```

In a multi-project build:

```bash
./gradlew :web-app:dependencies --configuration runtimeClasspath
```

Replace `web-app` with the actual module name. On Windows, use `gradlew.bat` instead of `./gradlew`.

### 8.2. Finding Why `spring-core` Was Selected

```bash
./gradlew dependencyInsight --dependency org.springframework:spring-core --configuration runtimeClasspath
```

You can query other modules:

```bash
./gradlew dependencyInsight --dependency org.springframework:spring-webmvc --configuration runtimeClasspath
./gradlew dependencyInsight --dependency org.springframework.security:spring-security-core --configuration runtimeClasspath
```

The insight report reveals the paths introducing the dependency and the selection reasons, such as conflict resolution, constraints, or forced versions. Read the selection reason rather than looking only at the final version.

### 8.3. Checking Build Plugin Dependencies

```bash
./gradlew buildEnvironment
```

This inspects the build script/plugin classpath. It differs from the application's `runtimeClasspath`. A build plugin can use a different library version without placing that library into the running application.

### 8.4. How Gradle Resolves Versions

When multiple versions are requested for the same module, Gradle's default behavior usually selects the higher version. However, constraints, platforms, rich version constraints, dependency substitution, and resolution rules can change the outcome.

Therefore, never say "Gradle always picks the highest version" without checking selection reasons. Use `dependencyInsight` to see exactly why a version was chosen.

## 9. Comparing Maven and Gradle

| Scenario | Maven | Default Gradle |
| --- | --- | --- |
| Same artifact has two versions at different depths | Chooses nearest definition | Usually chooses higher version |
| Equal depth | First declared dependency wins | Conflict resolution/constraints decide |
| Centralized version management | `dependencyManagement`, BOM | Platform/BOM, constraints, version catalogs |
| View full graph | `dependency:tree` | `dependencies` |
| Inspect why a module was picked | Verbose tree and effective POM | `dependencyInsight` |
| Exclude transitive dependency | `exclusions` | `exclude(...)` |
| Lock resolution results | Build/repository controls and appropriate plugins | Dependency locking |

A version chosen by default rules is not necessarily the most compatible version for the entire application. Build tools resolve the graph per their policies; developers must still verify compatibility.

## 10. Managing Versions with BOMs and Dependency Constraints

A **BOM (Bill of Materials)** is a POM acting as a curated set of managed versions. It helps modules within the same ecosystem use versions tested together.

### 10.1. Maven: Importing a BOM

If the app uses Spring Boot, let the Boot BOM manage Spring Framework, Spring Security, and many other libraries:

```xml
<properties>
    <spring-boot.version>4.0.10</spring-boot.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-dependencies</artifactId>
            <version>4.0.10</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.webflow</groupId>
        <artifactId>spring-webflow</artifactId>
        <version>4.0.2</version>
    </dependency>
</dependencies>
```

This example uses Spring Boot BOM 4.0.10, which aligns Spring Framework 7.0.11 and Spring Security 7.0.9 matching the dependency upgrades noted in Web Flow 4.0.2's release notes. This is a starting point illustrating alignment, not a guarantee that every integration outside Boot is compatible; still verify Servlet/Jakarta APIs, other starters, and the actual classpath.

If the project already uses Spring Boot's parent/BOM, avoid importing another BOM just to force a few Spring modules without understanding `dependencyManagement` precedence. Check the effective POM for final versions.

### 10.2. Maven: Declaring `dependencyManagement` Does Not Add Dependencies

For instance, placing `spring-core` in `dependencyManagement` only manages its version when requested. If source code directly uses `spring-core` classes, declare a direct dependency per project rules rather than relying accidentally on a transitive dependency.

### 10.3. Gradle: Using `platform`

With Gradle's native BOM support:

```kotlin
dependencies {
    implementation(platform(
        "org.springframework.boot:spring-boot-dependencies:BOOT_BOM_VERSION"
    ))

    implementation("org.springframework.webflow:spring-webflow:4.0.2")
}
```

Replace `BOOT_BOM_VERSION` with the Boot BOM version chosen by your app. `platform(...)` feeds dependency constraints from the BOM into resolution.

### 10.4. `platform` vs. `enforcedPlatform`

| Mechanism | Meaning |
| --- | --- |
| `platform(...)` | Applies constraints from the BOM; other constraints and requests still participate in resolution |
| `enforcedPlatform(...)` | Enforces versions from the BOM more strongly, potentially overriding requests from other dependencies |

`enforcedPlatform` is a strong tool and can even affect downstream library consumers if published. Prefer regular `platform`/constraints; only use enforced platforms when required by strict versioning policies and after testing impacts.

### 10.5. Do Not Mix Multiple Version Management Sources

A project may have a parent POM, imported BOMs, direct dependency versions, Gradle platforms, and resolution rules. When multiple places manage the same artifact, debugging becomes harder.

Document a single primary management source for each group:

- Spring Framework modules.
- Spring Security modules.
- Spring Web Flow modules.
- Jakarta APIs and implementations.
- Logging/JSON/validation providers.

## 11. Direct Dependencies, Optional Dependencies, and Exclusions

### 11.1. When to Declare Directly

If your application source code imports classes from an artifact, consider declaring it directly. For instance, if the app calls Spring Security APIs, that dependency should appear explicitly in the build rather than arriving solely via another starter.

This makes the build file accurately reflect source code dependencies and prevents dependencies from disappearing when an intermediate library updates its metadata.

### 11.2. Optional Dependencies

A library may mark a dependency as optional. In that case, the dependency is not necessarily propagated to applications using the library. If your application actually uses a feature requiring that optional dependency, the application must declare the appropriate dependency itself.

Do not assume that just because a library supports integrating JSF, validation, or logging, the corresponding implementation is always present on the classpath.

### 11.3. Exclusions in Maven

Example excluding a transitive dependency from one branch:

```xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>legacy-reporting-adapter</artifactId>
    <version>2.4.0</version>
    <exclusions>
        <exclusion>
            <groupId>org.springframework</groupId>
            <artifactId>spring-core</artifactId>
        </exclusion>
    </exclusions>
</dependency>
```

After excluding, if the application still needs `spring-core`, a compatible dependency must be supplied via BOM or explicit declaration. An exclusion does not replace the removed artifact on its own.

**Exclusions are scoped to one dependency path.** If `spring-core` is still pulled in through another branch, it remains in the graph. Re-check the tree after editing.

### 11.4. Exclusions in Gradle

```kotlin
dependencies {
    implementation("com.example:legacy-reporting-adapter:2.4.0") {
        exclude(
            group = "org.springframework",
            module = "spring-core"
        )
    }
}
```

Exclude a dependency only when you understand which APIs the adapter needs and have a compatible replacement artifact. Blindly excluding `spring-core`, `spring-webmvc`, or `spring-security-core` can turn a version conflict into a runtime `ClassNotFoundException`.

## 12. Why Sharing a Group Does Not Guarantee Compatibility

Spring Framework is split into multiple modules. Modules may share a naming convention, yet if releases are mixed, one module may call a method absent from another module.

Example Framework group:

```text
org.springframework:spring-core
org.springframework:spring-beans
org.springframework:spring-context
org.springframework:spring-expression
org.springframework:spring-aop
org.springframework:spring-web
org.springframework:spring-webmvc
org.springframework:spring-test
```

Manage them as a unified release train via the appropriate BOM or dependency management.

Spring Security also spans multiple modules:

```text
org.springframework.security:spring-security-core
org.springframework.security:spring-security-web
org.springframework.security:spring-security-config
org.springframework.security:spring-security-test
```

Aligning Spring Framework does not automatically prove Spring Security is compatible. Check version mappings/release notes for both.

### 12.1. Avoid Mixing `javax` and `jakarta`

Older applications may use `javax.servlet.*`, `javax.faces.*`, or Java EE APIs. Spring Framework 6 and Web Flow 3 moved to the Jakarta namespace; Spring 7/Web Flow 4 continue on the newer Jakarta generation.

`javax.servlet:javax.servlet-api` and `jakarta.servlet:jakarta.servlet-api` are two distinct APIs. They cannot substitute for each other merely by forcing versions. Errors can appear as `ClassNotFoundException`, `NoClassDefFoundError`, or servlet deployment failures.

Verify simultaneously:

- Spring Framework and Spring Web Flow release trains.
- Servlet API supplied by the container.
- JSF/Faces implementation if present.
- Bean Validation API/provider.
- `javax.*` vs. `jakarta.*` in imports and dependencies.
- `provided`/`runtime` scopes and packaged JARs.

## 13. Recognizing Version Conflict Symptoms

| Symptom | Common meaning | Where to check |
| --- | --- | --- |
| `NoSuchMethodError` | Runtime loaded a class with a different method signature than compile time | Artifact version containing the class, compile/runtime trees |
| `NoClassDefFoundError` | Required class missing or uninitialized at runtime | Scope, exclusions, packaging, missing dependencies |
| `ClassNotFoundException` | Classloader cannot find requested class name | Runtime classpath, container libraries, namespaces |
| `AbstractMethodError` | Implementation no longer matches interface/abstract class at runtime | API and implementation versions |
| `IncompatibleClassChangeError` | Member/class types changed in a binary-incompatible way | JARs containing duplicate classes or mismatched versions |
| `UnsupportedClassVersionError` | Bytecode compiled for a newer Java than runtime supports | Compile JDK target and runtime Java |
| `ClassCastException` on identically named class | Two identically named classes loaded by different classloaders or JARs | Classloaders and class origin |
| `javax`/`jakarta` errors | API namespaces from different generations | Framework, Servlet container, Faces/Validation |
| Multiple SLF4J providers warning | Multiple logging backends/providers on classpath | Logging dependency tree |
| Tests pass but deployment fails | Test, runtime, package, and container classpaths differ | `runtimeClasspath`, WAR/JAR, and server libs |

### 13.1. Clean Compilation Does Not Guarantee Runtime Compatibility

The compiler only validates APIs on the compile classpath. If the runtime classpath resolves an older version or the container supplies different classes, the app can compile yet fail when executing that code path.

For example, source code calls `SomeApi.newMethod()`. The compile classpath has the version containing that method, while the runtime classpath loads an older version lacking it. The JVM throws `NoSuchMethodError` when that path runs.

### 13.2. Two Versions of One Coordinate vs. Two JARs with Duplicate Classes

Build tools normally resolve a single version per module coordinate. However, two artifacts with different coordinates can still package identically named classes. The dependency tree may not flag these as the same module.

When suspecting duplicate classes, inspect actual JARs and classloaders. You may need duplicate-class analysis tools or archive inspection, not just version conflict reports.

## 14. Inspecting Actually Packaged JARs

The dependency tree reflects the resolved graph, yet the deployed application can receive or replace JARs via plugins, assemblies, containers, or shared library folders.

### 14.1. Maven: Build Classpath

```bash
mvn dependency:build-classpath -Dmdep.outputFile=target/classpath.txt
```

This writes the dependency classpath to a file. Use it to cross-check runtime configuration, though it does not replace inspecting the final WAR/JAR.

### 14.2. Inspecting an Executable JAR or WAR

In a Spring Boot executable JAR, dependencies typically live under `BOOT-INF/lib`. In a WAR, application dependencies typically live under `WEB-INF/lib`.

You can list archive contents using JDK/zip tools:

```bash
jar tf target/application.jar
jar tf target/application.war
```

Search the listing for Spring JARs and confirm two versions of the same module are not unexpectedly packaged together. For WARs deployed to an application server, also inspect shared libraries supplied by the server.

### 14.3. Finding Which JAR Supplied a Class

When a class is loaded at the wrong version, trace its source by:

- Enabling JVM class-loading logs for your Java version.
- Inspecting the class's `ProtectionDomain`/`CodeSource` in a debug environment.
- Using JAR inspection tools to locate the class.
- Checking container classloader delegation.

Do not guess solely from dependency names in `pom.xml`; the classloader may load classes from elsewhere.

## 15. Controlled Conflict-Resolution Workflow

Follow this workflow when encountering conflicts in Spring Web Flow:

```mermaid
flowchart TD
    A["Build or runtime reports error"] --> B["Identify failing class/artifact"]
    B --> C["Print dependency tree for exact module and configuration"]
    C --> D["Find all paths introducing the artifact"]
    D --> E["Determine selected version and reason"]
    E --> F{"Release train compatible?"}
    F -->|"No"| G["Pick compatible train version or upgrade intermediate dependency"]
    F -->|"Yes"| H["Inspect scope, packaging, and classloader"]
    G --> I["Use BOM/constraints or justified exclusion"]
    H --> J["Fix runtime/container classpath"]
    I --> K["Re-resolve and run tests"]
    J --> K
    K --> L{"Runtime and integration tests pass?"}
    L -->|"Not yet"| B
    L -->|"Pass"| M["Lock/record dependency graph"]
```

### Step 1: Capture the First Error and Related Artifact

Read the stack trace starting from the first meaningful exception, not just the last line. Record:

- Missing class or method.
- Module likely containing the class.
- Whether failure occurs at compile, test, startup, or runtime request.
- Whether it occurs in one environment or all environments.

### Step 2: Identify the Failing Classpath

- Compile error: check compile classpath.
- Test error: check test runtime classpath.
- Production runtime: check runtime classpath, archive, and container.
- Plugin/build error: check build plugin classpath.

### Step 3: Find All Dependency Paths

Use Maven tree or Gradle insight. Record which direct dependencies pull the conflicting module into the graph. Do not tweak versions before knowing the source.

### Step 4: Cross-Check the Release Train

Check Spring Web Flow, Spring Framework, Spring Security, Jakarta APIs, and Java. Establish one target release train before adjusting individual modules.

### Step 5: Pick the Minimal Fix

Prefer in order:

1. Upgrade the intermediate dependency to a compatible release.
2. Use a suitable BOM/platform to manage the module group together.
3. Add a direct dependency if source code actually uses that API or policy requires explicit version declaration.
4. Use constraints to bound allowed versions.
5. Exclude a transitive dependency when a compatible replacement exists and all paths have been checked.
6. Only use force/enforced rules with clear technical justification and test coverage.

### Step 6: Re-resolve and Re-test

Re-run tree/insight, confirm the selected version and runtime classpath. Then run compile, unit tests, integration tests, packaging, and verify the application on the target Servlet container.

## 16. Example: Resolving a Conflict in a Web Flow Project

Suppose a project upgrades to Spring Web Flow 4.0.2, yet an old adapter still pulls in Spring Framework 6.x.

### 16.1. Detection

Run:

```bash
mvn dependency:tree -Dverbose -Dincludes=org.springframework:*
```

The report shows several Framework modules requested at both 6.x and 7.x. This signals that the old adapter needs investigation.

### 16.2. Fix at the Dependency Source

Check for newer releases of the adapter. If a version supporting Spring 7 exists, upgrade the adapter first. This is usually the safest path because the adapter may have relied on changed older APIs.

If no suitable adapter release exists, consider:

- Replacing the adapter with a compatible library.
- Separating the legacy integration from the Spring-upgraded application.
- Using a controlled exclusion if the adapter remains compatible with the managed version.
- Keeping the app on the older release train until a complete upgrade path exists.

Do not force `spring-core:7.x` onto an adapter untested with Spring 7 and treat build success as proof of compatibility.

### 16.3. Post-Fix Verification

- Tree no longer shows unexpected Spring 6.x modules.
- Spring Framework modules belong to the same release train.
- Spring Security belongs to a compatible line.
- Test runtime classpath lacks no dependencies.
- App starts and handles real flow requests.
- WAR/JAR does not bundle old Spring JARs from `lib` folders or plugins.

## 17. Reproducible Builds and Long-Term Dependency Control

Once conflicts are resolved, keep resolution results stable.

### 17.1. Avoid Uncontrolled Dynamic Versions

Gradle example:

```kotlin
dependencies {
    implementation("org.springframework.webflow:spring-webflow:4.+")
}
```

Dynamic versions can resolve to a different release on the next build. For production applications, prefer pinned versions or intentionally managed dependency constraints.

In Maven, avoid `SNAPSHOT` or version ranges without repository and release governance.

### 17.2. Gradle Dependency Locking

You can enable dependency locking for configurations requiring reproducibility:

```kotlin
dependencyLocking {
    lockAllConfigurations()
}
```

Once enabled, run resolve/build tasks with the option to write lock state per project workflow:

```bash
./gradlew dependencies --write-locks
```

Lock files record resolved versions. When upgrading dependencies, review lock file updates and re-run tests; never delete lock files simply to turn a build green.

### 17.3. Maven Enforcer and Convergence Checks

Maven Enforcer can apply rules like `dependencyConvergence` to catch multiple versions of the same artifact in the graph. This rule can fail a build even when Maven resolves via nearest definition.

Use this rule when the team wants a consistent graph and can handle conflicting branches. Do not enable it blindly on a legacy project lacking a baseline, as it may surface many pre-existing issues that require planned remediation.

### 17.4. Tracking Security Advisories

Dependency conflicts and vulnerable dependencies are separate concerns, yet both require an accurate version graph. Monitor release notes and security advisories for Spring Web Flow, Spring Framework, Spring Security, and transitive libraries.

Spring Web Flow 3.0.2 and 4.0.1 were published to fix security issues involving Unified EL data binding and JS remoting responses. Web Flow 4.0.2 is a newer maintenance release on the 4.0 branch as of the article date. Do not stay on an older version simply because the current dependency graph resolves cleanly.

## 18. Checklist and Self-Practice Questions

### Dependency Verification Checklist

- [ ] Identified the exact Maven module or Gradle project to inspect.
- [ ] Inspected the right compile, runtime, and test classpaths.
- [ ] Printed dependency tree/insight instead of only reading build files.
- [ ] Traced all paths introducing conflicting artifacts into the graph.
- [ ] Distinguished requested versions from selected versions.
- [ ] Checked the build tool's mediation rules.
- [ ] Identified the Spring Web Flow release train.
- [ ] Spring Framework modules are managed synchronously.
- [ ] Spring Security modules are compatible with Spring Framework.
- [ ] Jakarta Servlet/Faces/Validation APIs match the container.
- [ ] `provided`, `runtime`, `test` scopes and Gradle configurations are set properly.
- [ ] Exclusions are justified and backed by compatible replacements.
- [ ] Final JAR/WAR contains no unexpected versions.
- [ ] Unit, integration, and runtime tests passed in a compatible environment.
- [ ] Dependency lock/BOM/Enforcer rules updated and reviewed.

### Self-Practice Questions

1. How does a direct dependency differ from a transitive dependency?
2. Why isn't a version in `pom.xml` necessarily the final version on the runtime classpath?
3. How does Maven nearest-definition work? What happens if two versions are at the same depth?
4. Which two different questions do Gradle's `dependencies` and `dependencyInsight` answer?
5. Does `dependencyManagement` automatically add a dependency to a Maven project?
6. How does `provided` differ from `runtime` and `test`?
7. Why can compilation succeed while runtime still throws `NoSuchMethodError`?
8. Why shouldn't `spring-core` be forced to a new version if `spring-webmvc` and other Spring modules stay old?
9. Does a Maven exclusion remove an artifact from every dependency branch?
10. When should a BOM/platform be preferred over declaring versions per module?
11. How does `platform` differ from `enforcedPlatform` in Gradle?
12. Why can't `javax.servlet` and `jakarta.servlet` replace each other simply by changing versions?
13. When is it necessary to inspect `WEB-INF/lib` or `BOOT-INF/lib` in addition to the dependency tree?
14. What does Maven Enforcer `dependencyConvergence` do and why can it fail a build?
15. Why does a cleanly resolved dependency graph still require integration tests?
16. How do you determine whether an error comes from an application dependency or from a Servlet container shared library?

## References

- [Spring Web Flow 3.0.2 Reference Guide — Requirements and Artifacts](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/)
- [Spring Web Flow Releases](https://github.com/spring-projects/spring-webflow/releases)
- [Spring Web Flow 3.0.2 and 4.0.1 Available Now — Spring Blog](https://spring.io/blog/2026/06/10/spring-webflow-4-0-1-and-3-0-2-available-now/)
- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism)
- [Apache Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html)
- [Apache Maven Dependency Plugin — Usage](https://maven.apache.org/plugins/maven-dependency-plugin/usage.html)
- [Gradle User Manual — Viewing and Debugging Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html)
- [Gradle User Manual — Using Resolution Rules](https://docs.gradle.org/current/userguide/resolution_rules.html)
- [Spring Boot Gradle Plugin — Managing Dependencies](https://docs.spring.io/spring-boot/gradle-plugin/managing-dependencies.html)
- [Spring Boot 4.0.10 Available Now — Spring Blog](https://spring.io/blog/2026/11/20/spring-boot-4-0-10-available-now)
- [Spring Framework — Supported Versions](https://github.com/spring-projects/spring-framework/wiki/Spring-Framework-Versions)

Examples focus on Maven and Gradle on the JVM. Versions in tables are release note milestones as of November 25, 2026; when applying, verify release notes, compatibility requirements, BOMs, and the actual classpath of your deployed application.
