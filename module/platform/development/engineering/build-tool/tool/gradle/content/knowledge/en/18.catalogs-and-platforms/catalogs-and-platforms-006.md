# Java Platform Plugin and Declaring Dependency Constraints in Gradle

## 1. Goals and Context

When a large Java application is split into multiple modules, each module may declare its own versions for Jackson, Guava, Commons Lang, SLF4J, JDBC drivers, or internal libraries. Left to manage versions individually, direct and transitive versions easily drift: module A uses `library-x:1.2`, module B uses `library-x:1.5`, and module C pulls `library-x:1.4` transitively. Gradle has conflict resolution, yet **Gradle successfully selecting one version does not prove that combination is compatible in API, ABI, or behavior**.

The **`java-platform`** plugin lets you create a **platform component dedicated to publishing dependency constraints**. Projects consuming the platform use `platform(project(":platform"))` or `platform("group:module:version")` to inherit the shared version policy. A platform produces no JAR and compiles no Java; its role is to **describe version requirements/recommendations**.

After this lesson, you will be able to:

1. Explain `java-platform`, platform components, dependency constraints, and Gradle conflict resolution.
2. Create a `:platform` subproject containing `constraints { api(...) ; runtime(...) }`.
3. Use `platform(project(":platform"))` in a consuming Java project and declare dependencies **without versions** when managed by the platform.
4. Understand why a constraint does not automatically add a library to the classpath and why a version from a constraint can still be upgraded.
5. Distinguish `api` and `runtime` constraints, as well as the `apiElements`/`runtimeElements` variants of a platform.
6. Use rich versions: `require`, `strictly`, `prefer`, `reject`, `because`.
7. Import a Maven BOM into a Java Platform using `javaPlatform { allowDependencies() }` and `api(platform("..."))`.
8. Publish a platform via `maven-publish`, and understand the differences between Gradle Module Metadata and Maven BOMs/POMs.
9. Distinguish `java-platform` from version catalogs and `enforcedPlatform`.
10. Use `dependencies`, `dependencyInsight`, dependency locking, and tests to verify actual resolution outcomes.

Examples use **Gradle Kotlin DSL**, Java 17, and real library versions for illustration. They are not presented as the latest versions or universally suitable defaults. The focus lies within the **Catalogs and platforms** topic of Build Tool Gradle.

## 2. What Is a Platform?

A Gradle Java Platform is a **software component with no sources/binaries**, dedicated to supplying dependency constraints so other projects resolve dependencies consistently.

Diagram:

~~~text
                  :platform
              (java-platform)
                    |
           constraints:
           commons-lang3 >= 3.14.0
           gson          >= 2.10.1
           slf4j-simple  >= 2.0.9 (runtime)
                    |
          +---------+----------+
          |                    |
          v                    v
      :app (Java)          :service (Java)
          |                    |
     platform(...)         platform(...)
          |                    |
     declare module        declare module
     without version       without version
          |                    |
          +------ Gradle resolves dependency graph
~~~

Constraints do not mean all three JARs are always downloaded into every project. They take effect **only if the corresponding dependency appears** in the graph, directly or transitively.

For example, the platform has:

~~~kotlin
dependencies {
    constraints {
        api("org.apache.commons:commons-lang3:3.14.0")
    }
}
~~~

A consumer using only Gson without declaring or transitively pulling Commons Lang will **not automatically receive** Commons Lang. To use Commons Lang, the consumer needs a dependency:

~~~kotlin
dependencies {
    implementation("org.apache.commons:commons-lang3")
}
~~~

In the consumer, omitting the version is valid when the platform or another constraint supplies a version requirement sufficient for resolution.

### 2.1. Constraint vs Direct Dependency

| Configuration | Adds Module to Graph? | Role |
| --- | --- | --- |
| `implementation("g:m:1.2")` | Yes | Direct dependency requesting version 1.2 |
| `constraints { implementation("g:m:1.2") }` | No, unless the module already appears elsewhere | Declares version requirement when the module is used |
| `implementation(platform(project(":platform")))` | Adds the platform component to graph; does not pull all constrained JARs | Applies the platform's version policy |
| `api("g:m:1.2")` inside `constraints` of a Java Platform | Does not pull JAR by itself | Constraint exported through the platform's API |
| `runtime("g:m:1.2")` inside `constraints` of a Java Platform | Does not pull JAR by itself | Constraint for the platform's runtime |

**Do not confuse `api(...)` inside `constraints {}` with `api(...)` in normal dependencies.** The configuration name may look the same, yet inside a `constraints` block you are declaring a constraint rather than a new dependency.

### 2.2. Why Have a Separate Platform Project?

Multi-module projects commonly aim to:

- Centralize tested library versions.
- Allow changing versions in one place and reviewing changes in a controlled manner.
- Separate business module dependency declarations from shared policy.
- Publish a “supported version set” for other modules in the same organization.
- Leverage Gradle's rich metadata to propagate constraints to consumers.

Be cautious: a **regular platform** does not automatically hard-lock the entire graph to its versions. Another dependency can request a higher version; Gradle resolves it according to active version/constraint rules.

## 3. How Does the `java-platform` Plugin Work?

In **platform/build.gradle.kts**:

~~~kotlin
plugins {
    `java-platform`
}
~~~

Groovy DSL equivalent:

~~~groovy
plugins {
    id 'java-platform'
}
~~~

Key points:

1. Creates the configurations needed to declare and **export constraints**.
2. Creates a Java Platform component with variants for compile and runtime.
3. Can publish the component as both Gradle Module Metadata and a Maven BOM.
4. Creates no Java compilation tasks or JARs containing classes.
5. **Cannot be applied together with `java` or `java-library` in the same project**: a project is either a binary-free platform or a project producing binaries.

If you want both a platform and a Java library, create **two separate projects**.

### 3.1. `api` and `runtime` Are Declarable Configurations

In the platform:

~~~kotlin
dependencies {
    constraints {
        api("com.google.code.gson:gson:2.10.1")
        runtime("org.slf4j:slf4j-simple:2.0.9")
    }
}
~~~

- `api`: constraint used when consumers compile against the platform; also appears at runtime because the runtime configuration extends `api`.
- `runtime`: additional constraint for the runtime graph, not necessarily applied to the compile classpath.

These names **do not** mean the platform project downloads Gson or SLF4J for itself. They are **declarable configurations** for publishing version requirements.

### 3.2. Platform Variants

The plugin provides typical outgoing variants:

| Variant | Meaning |
| --- | --- |
| `apiElements` | `api` constraints/dependencies for compile-time consumers |
| `runtimeElements` | `runtime` and `api` constraints for runtime consumers |
| `enforcedApiElements` | Enforced-semantics variant of constraints for compile |
| `enforcedRuntimeElements` | Enforced-semantics variant of constraints for runtime |

`runtime` extends `api`, so an `api` constraint is also present at runtime. When a consumer uses `enforcedPlatform(...)`, Gradle selects the matching enforced variant instead of the regular one.

You can inspect a project's variants with the appropriate task, for instance:

~~~bash
./gradlew :platform:outgoingVariants --console=plain
~~~

Task availability/report format may depend on the Gradle Wrapper version; if the task is absent, consult the documentation for your Wrapper version rather than assuming the platform lacks variants.

### 3.3. Why Does the Plugin Forbid Regular Dependencies by Default?

A platform's primary job is declaring constraints, so writing:

~~~kotlin
// Example not permitted with default java-platform settings.
dependencies {
    api("com.google.code.gson:gson:2.10.1")
}
~~~

will cause Gradle to **reject** direct dependencies on a Java Platform by default to prevent confusing a constraint with a dependency.

When there is a legitimate need such as **importing another BOM/platform**, you must opt in:

~~~kotlin
javaPlatform {
    allowDependencies()
}
~~~

Only then can you add a platform dependency like `api(platform("group:bom:version"))`. Do not enable `allowDependencies()` just to turn a platform into an ordinary library project; a platform still produces no bytecode.

## 4. Complete Lab: Java Platform + Java 17 Application

This lab includes all files, plugins, and commands. No publication or private repository login is required. You need a compatible Gradle Wrapper and JDK 17; the project downloads dependencies from Maven Central when network access is available.

### 4.1. Project Structure

~~~text
platform-lab/
├── settings.gradle.kts
├── platform/
│   └── build.gradle.kts
├── app/
│   ├── build.gradle.kts
│   └── src/main/java/demo/App.java
├── gradlew
├── gradlew.bat
└── gradle/
    └── wrapper/...
~~~

If a new project does not yet have a Wrapper, generate one with Gradle per your organization's process and use the Wrapper for all example commands.

**settings.gradle.kts**

~~~kotlin
rootProject.name = "platform-lab"

include(":platform", ":app")
~~~

### 4.2. platform/build.gradle.kts

~~~kotlin
plugins {
    `java-platform`
}

dependencies {
    constraints {
        // Dependencies that app uses at compile time and runtime.
        api("org.apache.commons:commons-lang3:3.14.0") {
            because("Tested Commons Lang version")
        }

        api("com.google.code.gson:gson:2.10.1") {
            because("Tested Gson version")
        }

        // Constraint needed only at runtime.
        runtime("org.slf4j:slf4j-simple:2.0.9") {
            because("Runtime logging provider for the demo environment")
        }
    }
}
~~~

Explanation:

- The `java-platform` plugin provides the `api` and `runtime` configurations.
- `constraints { api(...) }` publishes versions for Commons Lang and Gson **without placing any JARs on the classpath by itself**.
- `runtime(...)` illustrates a constraint used only when the resolver selects the platform's runtime variant.
- `because(...)` documents the rationale in Gradle dependency reports where supported.
- Versions are real examples for reproducibility; do not infer they are the latest.

### 4.3. app/build.gradle.kts

~~~kotlin
plugins {
    application
}

repositories {
    mavenCentral()
}

dependencies {
    // Import version policy declared by :platform.
    implementation(platform(project(":platform")))

    // No need to write the version again.
    implementation("org.apache.commons:commons-lang3")
    implementation("com.google.code.gson:gson")

    // Version comes from :platform's runtime constraint.
    runtimeOnly("org.slf4j:slf4j-simple")
}

java {
    toolchain.languageVersion.set(JavaLanguageVersion.of(17))
}

application {
    mainClass.set("demo.App")
}
~~~

Explanation:

1. `application` applies Java application conventions, including `:app:run`.
2. `implementation(platform(project(":platform")))` brings the platform into the graph.
3. The two `implementation` lines state only coordinates; versions come from the platform or other constraints.
4. `runtimeOnly` puts SLF4J Simple on the runtime classpath; its version comes from the constraint in the `runtime` variant.
5. If you omit `runtimeOnly(...)`, the runtime constraint **does not automatically add SLF4J Simple**.
6. `java.toolchain` uses Java 17; a JDK 17 or configured toolchain provisioning mechanism must be available.
7. `application.mainClass` specifies the main class to run.

### 4.4. app/src/main/java/demo/App.java

~~~java
package demo;

import com.google.gson.JsonObject;
import org.apache.commons.lang3.StringUtils;

public final class App {

    private App() {
    }

    public static void main(String[] args) {
        String message = StringUtils.capitalize("gradle");

        JsonObject json = new JsonObject();
        json.addProperty("message", message);

        System.out.println(json.toString());
    }
}
~~~

This is a valid Java 17 program. `StringUtils.capitalize` from Apache Commons Lang turns `"gradle"` into `"Gradle"`. Gson's `JsonObject` generates a JSON string containing the `message` field.

### 4.5. Running From the Root Directory

Linux/macOS:

~~~bash
./gradlew :app:run --console=plain
~~~

PowerShell:

~~~powershell
.\gradlew.bat :app:run --console=plain
~~~

**Stdout line printed by the Java program:**

~~~json
{"message":"Gradle"}
~~~

Gradle will also print task messages such as `:app:compileJava`, `:app:run`, and the build outcome. Do not treat Gradle's log lines as fixed stdout; only the JSON line above is generated by the example's Java code.

Run prerequisites: a JDK/toolchain and access to the repository holding the required modules. If offline without cached dependencies, Gradle will fail to resolve artifacts. That is an environment issue, not a flaw in Java Platform.

### 4.6. Inspecting Selected Versions and Constraints

~~~bash
./gradlew :app:dependencies \
  --configuration compileClasspath \
  --console=plain

./gradlew :app:dependencies \
  --configuration runtimeClasspath \
  --console=plain
~~~

PowerShell:

~~~powershell
.\gradlew.bat :app:dependencies --configuration compileClasspath --console=plain
.\gradlew.bat :app:dependencies --configuration runtimeClasspath --console=plain
~~~

Look for the relevant modules/constraints:

~~~text
project :platform
org.apache.commons:commons-lang3:3.14.0
com.google.code.gson:gson:2.10.1
org.slf4j:slf4j-simple:2.0.9
~~~

These are items to recognize, **not a verbatim transcript** of the full report: depending on Gradle version, a constraint is marked `(c)` or collapsed nodes appear as `(*)`.

Observe:

- `compileClasspath` has Gson and Commons Lang to compile `App`.
- `runtimeClasspath` additionally has SLF4J Simple because the consumer declared `runtimeOnly(...)`.
- Constraints from `:platform` apply to used modules without pulling in unused ones.

### 4.7. An Intentional Experiment

In `app/build.gradle.kts`, try deleting the line:

~~~kotlin
runtimeOnly("org.slf4j:slf4j-simple")
~~~

Then inspect `runtimeClasspath` again. Even though the platform still has `runtime("org.slf4j:slf4j-simple:2.0.9")`, SLF4J Simple **is no longer added merely due to the constraint** (unless another dependency pulls it in). This empirically verifies what “a constraint is not a dependency” means.

Restore the line if you want to keep the original example.

## 5. How Gradle Uses Constraints When Selecting Versions

Suppose:

~~~text
:platform requests constraint -> commons-lang3:3.14.0
:app requests                 -> commons-lang3 (no version)
other-library requests        -> commons-lang3:3.15.0
~~~

Gradle can select `3.15.0` if other requirements permit. **A regular constraint is not a hard pin**, but acts as a version requirement (typically at least the stated version) during conflict resolution.

Even when a single module has multiple requested versions, Gradle chooses one version for the configuration per applicable rules. Do not conclude Gradle runs both 3.14.0 and 3.15.0 at once just because both appear in the graph as requested dependencies.

### 5.1. Practical Considerations

- Constraints operate in the **resolved configuration**, such as `compileClasspath`, `runtimeClasspath`.
- A platform imported into the wrong configuration may not affect the graph you are inspecting.
- A transitive dependency requesting a higher version can still cause the resolved version to exceed the platform constraint.
- If `strictly` or enforced rules exist, version selection can narrow or fail.
- Changing a constraint affects **selected versions**, not the code of already published libraries.
- A version valid under Gradle rules can still be incompatible with expected API/runtime behavior; you must test.

### 5.2. `require` Does Not Mean an Exact Pin

In Gradle rich versions, `require("3.14.0")` (and bare version declarations by default) generally allows a higher version request in the graph to upgrade the selected version. To prevent upgrades beyond a range, consider `strictly("...")`, but only with compatibility justification.

This is the crucial distinction between **“suggesting/requiring a minimum version”** and **“restricting the set of accepted versions”**.

## 6. `api` and `runtime` Constraints: Choosing the Right Scope

With the Java Platform plugin:

~~~kotlin
dependencies {
    constraints {
        api("com.google.code.gson:gson:2.10.1")
        runtime("org.slf4j:slf4j-simple:2.0.9")
    }
}
~~~

Read this as:

- `api`: constraints consumers need when compiling against modules governed by the platform's policy. They also affect runtime because `runtime` extends `api`.
- `runtime`: constraints needed only at the consumer's runtime, such as a JDBC driver or logging provider not referenced directly in compiled code.

Example of a platform managing `org.postgresql:postgresql` at runtime:

~~~kotlin
dependencies {
    constraints {
        runtime("org.postgresql:postgresql:42.7.3")
    }
}
~~~

If an application compiles only against JDBC APIs and loads the PostgreSQL driver at runtime, the consumer can declare:

~~~kotlin
dependencies {
    implementation(platform(project(":platform")))
    runtimeOnly("org.postgresql:postgresql")
}
~~~

This is an **additional illustrative snippet** and is not part of the standalone runnable lab in section 4; an appropriate project/plugin and JDBC-using dependency setup is needed. If the driver is referenced directly in compiled code, revisit its scope declaration.

### 6.1. Do Not Force Every Dependency Into `api`

Some libraries are used only at runtime. Putting all constraints under `api` can unnecessarily propagate version policy into compile graphs. `runtime` enables tighter scoping.

Conversely, an API library exposing `SomeLibraryClass` in its public interface needs that dependency declared under `api` of the **library project**, not just `implementation`. That is a separate aspect: distinguish `api` exposure of a `java-library` consumer from `api` constraints of a `java-platform`.

### 6.2. Platform Configurations Are Not a Compile Classpath

Do not try to run `:platform:compileJava` or create `sourceSets` in a platform project. `java-platform` **has no Java sources**. To check constraints, resolve a consumer's classpath or inspect published metadata rather than expecting class outputs from the platform.

## 7. Rich Version Constraints: strictly, require, prefer, reject, and because

When a bare version cannot express the real requirement, you can declare richer constraints in `:platform`.

Example **replacing/adjusting** the Commons Lang constraint in `platform/build.gradle.kts`:

~~~kotlin
dependencies {
    constraints {
        api("org.apache.commons:commons-lang3") {
            version {
                strictly("[3.14,4.0[")
                prefer("3.14.0")
                reject("3.15.0")
            }
            because(
                "Policy example accepting only the 3.x line " +
                "and needing to exclude a verified candidate"
            )
        }
    }
}
~~~

**Important note:** the version number in `reject("3.15.0")` here **only illustrates syntax**, not a claim that that real-world release has a security or ABI defect. In real projects, only reject versions with justification and a ticket/changelog reference.

| Component | Meaning |
| --- | --- |
| `require("3.14.0")` | Requests a suitable version; can still be upgraded via conflict resolution |
| `strictly("[3.14,4.0[")` | Accepts only versions in this interval under strict semantics |
| `prefer("3.14.0")` | States a preferred version when other requirements do not dictate otherwise |
| `reject("3.15.0")` | Excludes a specific candidate from the allowed set |
| `because("...")` | Documents the policy rationale, aiding maintenance and diagnosis |

Maven/Gradle range syntax `[3.14,4.0[` denotes **inclusive lower bound, exclusive upper bound**. It is a meaningful way to bound a major branch, though specific versions inside the interval still require testing.

### 7.1. `strictly` Is a Strong Constraint, Not a “Default Choice”

If A requires `strictly("3.14.0")` and B needs an API introduced in 3.16.0, Gradle can report a conflict or apply precedence rules across strict declarations at different graph depths. Do not treat `strictly` as a way to silence every warning by pinning an arbitrary version.

Current Gradle documentation notes that **strict declarations at the same level intersect**, whereas strict declarations at different depths follow **precedence rules**. Consult `dependencyInsight` and documentation for your exact Gradle version rather than assuming all strict constraints simply intersect or always override resolution strategies.

In particular, `resolutionStrategy.force(...)` or custom resolution rules in a consuming project can override constraints. Such mechanisms are **strong overrides** and should be avoided if platforms/rich versions can express the policy.

### 7.2. Strict Versions of a Platform Are Endorsed

An easily missed detail: **regular `platform(...)` still endorses `strictly` constraints published by the platform**. This means “a regular platform allows upgrades” applies to regular constraints, **not when the platform itself carries a strict version preventing upgrades**.

Gradle also offers `doNotEndorseStrictVersions()` on platform dependencies to alter this behavior in special cases. Only use it when you fully understand its impact and have inspected the graph; do not enable it just to bypass an undiagnosed incompatibility error.

## 8. Platform vs enforcedPlatform

Gradle offers two ways to consume a platform:

~~~kotlin
dependencies {
    implementation(platform(project(":platform")))
}
~~~

and:

~~~kotlin
dependencies {
    implementation(enforcedPlatform(project(":platform")))
}
~~~

Differences:

| Approach | Purpose | Considerations |
| --- | --- | --- |
| `platform(...)` | Applies constraints/recommendations and strict rules published by the platform | Regular constraints can still be upgraded by the graph |
| `enforcedPlatform(...)` | **Enforces the platform's versions** more aggressively | Can force a consumer onto a version lacking an API required by another dependency |
| `strictly` on individual constraints | Bounds only a specific module or range | Inspect graph/rules to understand conflicts and consumer behavior |

`enforcedPlatform` can downgrade a dependency requested by another module, causing runtime failures. It can also **propagate enforced semantics to consumers** when you publish a library that depends on an enforced platform.

Generally:

- For a **final application** tested as a whole, `enforcedPlatform` can be considered when policy pinning is genuinely required.
- For a **library consumed by many projects**, prefer regular platforms/constraints and avoid forcing a consumer's entire dependency graph.
- If one module needs a strict bound, declare a per-module strict constraint with a clear rationale instead of enforcing the entire BOM.

**Enforcement does not prove binary compatibility.** An older forced JAR may lack a method another library expects; verify with runtime/integration tests.

## 9. Importing a Maven BOM Into an Internal Java Platform

An organization does not necessarily have to re-declare every vendor version manually. When an official BOM exists, you can **import** it and add custom constraints on top.

Example Java Platform managing Jackson via its BOM:

~~~kotlin
plugins {
    `java-platform`
}

repositories {
    mavenCentral()
}

javaPlatform {
    // Required if java-platform adds a dependency on another platform.
    allowDependencies()
}

dependencies {
    api(
        platform("com.fasterxml.jackson:jackson-bom:2.17.2")
    )

    constraints {
        api("org.apache.commons:commons-lang3:3.14.0")
    }
}
~~~

This is an **alternative `platform/build.gradle.kts`** to the first example; do not combine both blindly. Key points:

1. `api(platform("..."))` is a **platform dependency**; it imports constraints from the Jackson BOM.
2. `javaPlatform { allowDependencies() }` is required because Java Platform forbids **regular dependencies** by default, including platform dependencies.
3. `constraints { api(...) }` adds custom organizational policy.
4. `repositories { mavenCentral() }` is required if resolving the BOM from Maven Central; organizations may use an internal mirror instead.
5. Consumers continue using `implementation(platform(project(":platform")))` and declare Jackson modules without their own versions when managed by the BOM.

Consumer example:

~~~kotlin
dependencies {
    implementation(platform(project(":platform")))
    implementation("com.fasterxml.jackson.core:jackson-databind")
    implementation("org.apache.commons:commons-lang3")
}
~~~

This is a **`dependencies` snippet** requiring the Java plugin and repositories on the consumer. Do not treat a Maven POM file as a regular JAR when your intent is pulling constraints — `platform(...)` expresses the proper variant.

### 9.1. Gradle Native Platforms and Maven BOMs

Maven BOMs convey versions primarily via `dependencyManagement`. Gradle Platforms add separation between API/runtime variants and rich constraints. When translated into a Maven POM, **some Gradle metadata details lack an exact representation**.

Therefore, if your organization has both Maven and Gradle consumers, test the published output and the version policy each tool sees. Do not assume a Maven POM preserves every Gradle `strictly`, `reject`, and scope detail.

## 10. Platform Constraints Across Internal Subprojects

A Java Platform does not manage only dependencies from Maven Central. It can also declare constraints for **project modules** in the same build, e.g.:

~~~text
:platform
:core
:api
:app
~~~

In `platform/build.gradle.kts`:

~~~kotlin
plugins {
    `java-platform`
}

dependencies {
    constraints {
        api(project(":core"))
        api(project(":api"))
    }
}
~~~

This is **another platform pattern** and cannot be used unless `:core`/`:api` are included in `settings.gradle.kts`. Upon publishing, Gradle translates project constraints into `group:name:version` coordinates in Maven/Gradle metadata per publishing rules.

**Do not confuse project constraints with project dependencies:** declaring a constraint does not add `:core` to app. App still needs:

~~~kotlin
dependencies {
    implementation(platform(project(":platform")))
    implementation(project(":core"))
}
~~~

This snippet is for an app project with the Java plugin applied. `:core` is used because of the **direct dependency**, while platform policy governs versions/published constraints when applicable.

### 10.1. Caveats

- If internal projects do not share a release train, do not force a common version merely because they belong to the same organization.
- Project modules need sensible `group`, `version`, and publication metadata when published.
- Never create a real dependency cycle `:platform -> :core -> :platform` that renders the graph unresolvable.
- In multi-project builds, rely on project dependencies and variant-aware resolution instead of hardcoding JAR paths from another module.

## 11. Publishing a Java Platform as a Maven BOM

If multiple repositories need to share the same version policy, you can **publish the platform project**.

Example `platform/build.gradle.kts`:

~~~kotlin
import org.gradle.api.publish.maven.MavenPublication

plugins {
    `java-platform`
    `maven-publish`
}

group = "org.example.build"
version = "1.0.0"

dependencies {
    constraints {
        api("org.apache.commons:commons-lang3:3.14.0")
        api("com.google.code.gson:gson:2.10.1")
        runtime("org.slf4j:slf4j-simple:2.0.9")
    }
}

publishing {
    publications {
        create<MavenPublication>("javaPlatformBom") {
            from(components["javaPlatform"])
        }
    }
}
~~~

This is an **alternative file** for the lab's `platform/build.gradle.kts`: its goal is illustrating publication, not requiring you to overwrite the original file automatically. The `maven-publish` plugin creates publishing tasks.

To test locally, use the Gradle Wrapper:

~~~bash
./gradlew :platform:publishToMavenLocal --console=plain
~~~

This command publishes to the **Maven local repository** (typically under `~/.m2/repository`) without uploading to a remote server. For real remote publishing, configure `publishing.repositories` and proper authentication with workflow approval.

When published properly:

- **Gradle Module Metadata (`.module`)** preserves richer details such as variants and rich constraints.
- The **Maven POM** of a Java Platform is a BOM containing `<dependencyManagement>` representing constraints as far as Maven supports.
- Differences in scopes/variants/rich constraints can cause Maven consumers to see a policy **not completely identical** to Gradle consumers.
- The published component must be `components["javaPlatform"]`, **not** `components["java"]`. Platforms have no Java JAR component.

### 11.1. Creating Meaningful Platform Versions

`group`, `version`, and artifact name (usually matching project name `platform`) form the publication coordinate, e.g., `org.example.build:platform:1.0.0`.

A platform version should represent the **tested policy** of the dependency set, rather than matching any single library's version by default. Updating multiple constraints together can constitute a new platform release.

### 11.2. Consumers Outside the Multi-Project Build

Once the platform is published to an appropriate repository and access is granted:

~~~kotlin
dependencies {
    implementation(
        platform("org.example.build:platform:1.0.0")
    )
    implementation("org.apache.commons:commons-lang3")
}
~~~

This is a **consumer snippet**. An appropriate repository must exist in `repositories` or `dependencyResolutionManagement` so Gradle can locate both the platform and the library. Publishing locally does not make it available on an organization's remote server.

### 11.3. Groovy DSL Publishing Equivalent

~~~groovy
plugins {
    id 'java-platform'
    id 'maven-publish'
}

group = 'org.example.build'
version = '1.0.0'

dependencies {
    constraints {
        api 'org.apache.commons:commons-lang3:3.14.0'
    }
}

publishing {
    publications {
        javaPlatformBom(MavenPublication) {
            from components.javaPlatform
        }
    }
}
~~~

In a real Groovy project, the Gradle `MavenPublication` API must be available in the DSL. This is the conceptually corresponding **Gradle Groovy DSL pattern**; the earlier Kotlin DSL version is the primary example.

## 12. Version Catalogs Do Not Replace Java Platforms

Both tools help centralize versions, yet they **operate at different layers**.

| Property | Version Catalog | Java Platform |
| --- | --- | --- |
| Configuration source | Usually `gradle/libs.versions.toml` | A Gradle project using `java-platform` or a published platform module |
| Consumption syntax | `implementation(libs.gson)` | `implementation(platform(project(":platform")))` |
| Role | Aliases to declare dependencies/versions at the call site | Constraints influencing the **resolution graph**, including transitive modules |
| Automatically adds JARs? | Only when an alias is used in a dependency declaration | No; platform policy does not pull every JAR into the graph |
| Publishes policy as Maven BOM? | Not automatically | Yes, via `maven-publish` |
| Manages API/runtime constraints? | Not the default mechanism | Has Java Platform's `api` and `runtime` |
| Rich versions | Can declare versions and constraints via aliases | Native dependency constraints can use `strictly`/`prefer`/`reject` |

A version catalog lets every project write `libs.gson`, yet **does not prevent** a transitive dependency elsewhere from pulling in a different Gson version. A Java Platform injects constraints into the graph to handle that situation.

### 12.1. Combining Catalogs and Platforms

`gradle/libs.versions.toml`:

~~~toml
[versions]
gson = "2.10.1"
commons-lang = "3.14.0"

[libraries]
gson = { module = "com.google.code.gson:gson", version.ref = "gson" }
commons-lang = { module = "org.apache.commons:commons-lang3", version.ref = "commons-lang" }
~~~

In `platform/build.gradle.kts`, aliases can be used when the version catalog is configured and Gradle generates `libs` accessors:

~~~kotlin
plugins {
    `java-platform`
}

dependencies {
    constraints {
        api(libs.gson)
        api(libs.commons.lang)
    }
}
~~~

In the consumer, **importing the platform** is still required:

~~~kotlin
dependencies {
    implementation(platform(project(":platform")))
    implementation("com.google.code.gson:gson")
}
~~~

This is an **additional integration pattern**, separate from the main lab files; do not maintain two conflicting version sources at once. If a catalog and a platform define the same module with different versions, clarify the source of truth and inspect the graph.

### 12.2. Aliases Do Not Automatically “Pin” the Classpath

`implementation(libs.gson)` creates a dependency version from the catalog. Platform constraints can upgrade the actual version when other requirements exist, and conversely an alias creates no transitive policy for modules the consumer does not declare.

Use `dependencyInsight` to observe the **selected version** instead of drawing conclusions from the alias string.

## 13. Direct Dependency Constraints vs Java Platform

For a single project, Gradle allows declaring constraints right inside that project:

~~~kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("com.google.code.gson:gson")

    constraints {
        implementation("com.google.code.gson:gson:2.10.1") {
            because("The application has been tested with this Gson version")
        }
    }
}
~~~

This is a **standalone syntax example**; it creates no `java-platform` project. The constraint applies within the scope of the corresponding configuration.

### When to Use Which?

- **Small app, few dependencies:** direct constraints can be simpler than creating a platform subproject.
- **Multiple subprojects sharing a version set:** centralized Java Platform, easy to share.
- **Trusted vendor BOM exists:** import the BOM with `platform(...)`; no need for a custom platform unless needed.
- **Want custom company policy on top of a vendor BOM:** Java Platform with `allowDependencies()` importing the BOM.
- **Just want IDE-autocompleted aliases:** Version catalog.

Do not create a platform solely to manage one dependency in a simple app if it adds unnecessary structural complexity.

## 14. Viewing the Dependency Graph and Understanding Notation

In the multi-module lab, run:

~~~bash
./gradlew :app:dependencies \
  --configuration runtimeClasspath \
  --console=plain
~~~

A Gradle output snippet may use these markers:

~~~text
+--- project :platform
|    +--- org.apache.commons:commons-lang3:3.14.0 (c)
|    +--- com.google.code.gson:gson:2.10.1 (c)
|    \--- org.slf4j:slf4j-simple:2.0.9 (c)
+--- org.apache.commons:commons-lang3 -> 3.14.0
+--- com.google.code.gson:gson -> 2.10.1
\--- org.slf4j:slf4j-simple -> 2.0.9
~~~

**This is only a structural illustration**, not a promise of exact order, complete dependencies, or indentation; SLF4J's transitive dependencies and collapsed nodes may also appear.

Common symbols:

- `versionA -> versionB`: Gradle selected `versionB` instead of the requested version.
- `(c)`: a **constraint**, not an independent dependency artifact.
- `(*)`: subtree already printed elsewhere, omitted to avoid repetition.
- `FAILED`: a dependency/variant could not be resolved.
- Selection reasons may include `By constraint`, `By conflict resolution`, `Forced`, `Selected by rule`.

When the displayed version differs from a platform constraint, do not guess: run `dependencyInsight` to locate the influencing source.

## 15. `dependencyInsight`: Why Did Gradle Select This Version?

From the project root:

~~~bash
./gradlew :app:dependencyInsight \
  --dependency com.google.code.gson:gson \
  --configuration runtimeClasspath \
  --console=plain
~~~

PowerShell:

~~~powershell
.\gradlew.bat :app:dependencyInsight --dependency com.google.code.gson:gson --configuration runtimeClasspath --console=plain
~~~

`dependencyInsight` shows:

1. **Selected version** of the module.
2. **Requested versions** from various dependencies.
3. **Selection reason** such as “By constraint” or “By conflict resolution”.
4. Transitive dependency paths leading to that module.
5. Selected component attributes/variants.

If a direct dependency had requested a different version, you might see:

~~~text
com.google.code.gson:gson:2.9.0 -> 2.10.1
~~~

That indicates an older request was upgraded to `2.10.1` in the graph, **not that two Gson JARs were downloaded for the same module**.

### 15.1. Questions to Ask Before Resolving a Conflict

- Which module actually **demands** the newer/older version?
- Is the platform applied to the **right configuration**?
- Which constraints are `strictly`/`reject`, and which are merely `require`?
- Are `force(...)`/resolution rules overriding the policy?
- Is artifact metadata missing a version/capability/variant?
- Are the libraries binary-compatible across the version change?
- Have tests been run against the real `runtimeClasspath`?

Explain the graph first, change versions second.

### 15.2. Compile and Runtime Can Differ

A Java task can compile against library version X while the runtime graph picks Y due to a `runtimeOnly` dependency or different constraint. When hitting `NoSuchMethodError` or `NoClassDefFoundError`, inspect both:

~~~bash
./gradlew :app:dependencies --configuration compileClasspath
./gradlew :app:dependencies --configuration runtimeClasspath
~~~

A platform does not prove binary compatibility. It manages **version policy**, whereas correctness depends on tests, ABI, and runtime classpath.

## 16. Incompatibilities and Conflicts: Common Pitfalls

### 16.1. `NoSuchMethodError` Despite a Clean Compile

A library compiled against a newer API may call a method missing from an older JAR loaded at runtime. If a platform/`enforcedPlatform` forces a version too low, the build may still produce artifacts yet fail at runtime.

How to handle:

1. Identify the JAR/class containing the method from the stack trace.
2. Inspect `runtimeClasspath`, the selected version, and `dependencyInsight`.
3. Cross-check BOM release notes or the vendor compatibility matrix.
4. Upgrade the platform/BOM and related modules when needed.
5. Run integration/smoke tests; do not edit a version in only one place.

### 16.2. `NoClassDefFoundError`

This can indicate a missing runtime dependency, an improper exclusion, a wrong variant, or classloader issues. A constraint on a module **does not add that module by itself**; if the runtime dependency was never declared, adding a constraint will not resolve the missing class.

### 16.3. Two Logging Providers on the Same Classpath

Two distinct modules providing the same capability or class can collide, even if the SLF4J API version was aligned by a platform. No BOM guarantees a project brings only one logging provider onto runtime unless metadata enforces capabilities. Inspect the graph, capabilities, or exclude the unwanted provider.

### 16.4. Gradle Selects a Version Higher Than the Constraint

This can be normal behavior for regular constraints when another dependency requests a higher version. Run `dependencyInsight` before reaching for `strictly` or `enforcedPlatform`. Strong mechanisms may fix one specific version drift while creating incompatibilities elsewhere.

### 16.5. `Unresolved reference: api` in a Platform Script

Check:

- Did you apply `plugins { \`java-platform\` }`?
- Is the code inside `dependencies { constraints { api(...) } }`?
- Did you accidentally apply the Java plugin instead of the Java Platform plugin?
- Have the Kotlin DSL script/IDE been synced after changing plugins?

In Java Platform, `api` and `runtime` are provided by the plugin; do not assume generated accessors exist inside a Kotlin task class or differently scoped build logic.

## 17. Upgrading a Platform in a Controlled Way

A version-change workflow should follow these steps:

1. Verify the vulnerability/feature/compatibility requirement against vendor documentation.
2. Update platform constraints or the imported BOM version.
3. Run `:app:dependencyInsight` for affected modules.
4. Compare **compileClasspath and runtimeClasspath** before and after.
5. Run unit/integration/smoke tests.
6. If using dependency locking, update and review `gradle.lockfile`.
7. If the platform is published, bump the platform version and release metadata/POM properly.
8. For Maven consumers, check the BOM POM and managed versions; for Gradle, check `.module`.
9. Never blindly “force” a version just to turn CI green without checking what APIs other libraries call.
10. Document the reason using `because(...)` or the platform's changelog.

### 17.1. Dependency Locking and Platforms Solve Two Different Problems

- Java Platform: **defines version requirements/recommendations**.
- Dependency locking: **records the final resolved versions** of locked configurations.
- Version catalog: convenient aliases in build code.
- Dependency verification: checks artifact integrity via hashes/signatures.
- Tests: verify the module combination actually works.

They work well together. For example, when bumping a platform constraint causes the graph to pick a new version, `gradle.lockfile` must be updated per workflow rather than keeping the stale lock and mistakenly thinking the platform failed to take effect.

Snippet enabling locking in a **consumer project**:

~~~kotlin
dependencyLocking {
    lockAllConfigurations()
}
~~~

Then create/update locks for resolved configurations:

~~~bash
./gradlew :app:dependencies \
  --configuration runtimeClasspath \
  --write-locks
~~~

This is a separate workflow requiring review and committing lockfiles per policy. It is neither mandatory for every demo project nor a substitute for a BOM/platform.

## 18. Design Mistakes to Avoid

| Mistake | Why It Is Wrong or Risky | Resolution |
| --- | --- | --- |
| Using `java-platform` with `java`/`java-library` in one project | Incompatible plugins; a platform produces no JAR | Split `:platform` and `:app`/`:lib` |
| Writing `dependencies { api("g:m:1.0") }` without `constraints` | Platform forbids regular dependencies by default | Wrap inside `constraints { api(...) }` |
| Enabling `allowDependencies()` just to dump JARs into platform | Confuses platform and library goals | Keep constraints; opt in only to import another platform/BOM |
| Assuming constraints auto-download libraries | Constraints do not add modules | Consumers must declare direct/transitive dependencies |
| Adding only an `api` constraint and expecting the module present | Real dependency declaration is needed | Check consumer `dependencies` |
| Using `implementation` in a platform script | Java Platform uses `api`/`runtime` for constraints | Use `constraints { api(...) }` |
| Omitting `platform(...)` in consumer | Does not select the platform variant | Import the platform explicitly |
| Confusing catalog with platform | Catalogs do not govern transitive graphs automatically | Use platforms to publish constraints |
| Hardcoding versions in every consumer next to the platform | Duplicate source of truth, prone to drift | Omit explicit versions on managed modules where appropriate |
| Thinking a regular platform hard-pins everything | Bare constraints can still be upgraded | Inspect graph; use strict/enforced only with justification |
| Enabling `enforcedPlatform` on a shared published library | Can coerce consumer graphs | Prefer regular platforms and check policies |
| Declaring `strictly` with no rationale | Easily breaks upgrades with resolution failures | Use ranges/`because` and tests |
| Assuming `runtime` constraints apply to compile | Separate runtime scope | Use `api` if compile needs it |
| Misreading `(c)` in dependency trees | Constraint, not a JAR artifact | Use `dependencyInsight` |
| Running only `:platform:build` to test Java code | Platform compiles no sources | Run consumer tests and dependency reports |
| Publishing via `components["java"]` | Platform has its own `javaPlatform` component | Use `components["javaPlatform"]` |
| Assuming Maven POM preserves all rich versions | Maven format is more limited than Gradle Module Metadata | Test Maven/Gradle consumers separately |
| Changing constraints without updating lockfiles | Lock state may be stale | Regenerate/review lockfiles |
| Checking only `compileClasspath` on runtime errors | Classpaths can differ | Check `runtimeClasspath` and packaging |
| Using `force` to hide incompatibilities | Can downgrade below required APIs | Find root cause and upgrade BOM/platform |
| Manually duplicating a vendor BOM | High maintenance and version drift | Import vendor BOM with `allowDependencies` if needed |

## 19. Self-Check Exercises

**Question 1.** A Java Platform has constraint `api("org.apache.commons:commons-lang3:3.14.0")`, yet the consumer neither declares Commons Lang nor pulls it transitively. Is the JAR on the classpath?

**Answer:** No. Constraints only participate in version selection **if the module appears in the graph**.

**Question 2.** A platform project already applies `java-platform`. Can you also apply `java-library` to produce a JAR from the platform?

**Answer:** No. A platform project produces no binaries. Split platform and library into separate subprojects.

**Question 3.** What is the standard syntax when `:app` wants to adopt `:platform`'s policy?

**Answer:**

~~~kotlin
dependencies {
    implementation(platform(project(":platform")))
}
~~~

Then declare the modules app needs; not every module in constraints is added automatically.

**Question 4.** To place a version constraint on a logging provider for runtime only, what should you write in the Java Platform?

**Answer:**

~~~kotlin
dependencies {
    constraints {
        runtime("org.slf4j:slf4j-simple:2.0.9")
    }
}
~~~

The consumer still needs `runtimeOnly("org.slf4j:slf4j-simple")` to actually include that provider.

**Question 5.** Why cannot a vendor BOM be imported via `api(platform("..."))` in a platform project by default?

**Answer:** Java Platform rejects regular **dependencies** by default, including platform dependencies. Enable `javaPlatform { allowDependencies() }` intentionally.

**Question 6.** Does `platform(...)` always ignore `strictly` constraints defined inside the platform?

**Answer:** No. A Gradle regular platform **endorses strict versions** published by the platform by default. Only bare regular constraints can be upgraded flexibly.

**Question 7.** To publish a Java Platform as a Maven BOM, which component do you use?

**Answer:** `from(components["javaPlatform"])` inside a `MavenPublication` with `maven-publish`.

**Question 8.** Does `libs.gson` in a version catalog replace `implementation(platform(project(":platform")))`?

**Answer:** No. A catalog declares aliases for direct dependencies; a platform supplies constraints influencing the graph.

**Question 9.** Why did Gradle pick version 2.0 even though the platform specifies 1.8?

**Answer:** A regular constraint allows the graph to select a higher version per another request. Run `dependencyInsight` to inspect request sources/rules rather than guessing.

**Question 10.** When should `enforcedPlatform` be used?

**Answer:** When a final application has a clear reason to enforce and has tested the entire stack; avoid using it by default in libraries with external consumers.

**Question 11.** Does `because(...)` alter version selection?

**Answer:** Not directly. It records the rationale behind a constraint so maintainers and dependency reports clearly explain the policy.

**Question 12.** If an actual artifact in a Maven repository has its bytes altered without changing its version number, does the platform detect it?

**Answer:** No. Platforms manage versions; you need integrity checks/dependency verification and repository security.

## 20. Final Checklist Before Adopting in Real Projects

1. Decide which modules should be managed **centrally** and which by a vendor BOM.
2. Create `:platform` with `java-platform`, without applying Java/JAR plugins.
3. Place bare constraints in `api` or `runtime` according to actual scope.
4. Use `strictly`/`reject` only with evidence, documenting with `because(...)`.
5. Consumers import `platform(project(":platform"))` in the right configuration and add only modules they actually use.
6. If external BOMs are needed, import via `javaPlatform.allowDependencies()` and `api(platform(...))`.
7. Inspect `compileClasspath`/`runtimeClasspath` and run `dependencyInsight` to verify selected versions.
8. Run tests and smoke tests when bumping versions, especially for release-train modules.
9. To share across multiple repositories, publish the `javaPlatform` component with metadata/POM and test compatibility.
10. Distinguish platforms from version catalogs and lockfiles; never use one tool to replace all others.
11. Control repository URLs/TLS/credentials if the platform or BOM resides in a private repo.
12. Check your **Gradle Wrapper version** before using specialized APIs; never assume `current` documentation matches an older build.

**Quick-reference rules:**

~~~text
PLATFORM PROJECT
    plugins { `java-platform` }
    dependencies { constraints { api("g:m:v"); runtime("g:n:v") } }

CONSUMER
    implementation(platform(project(":platform")))
    implementation("g:m")

IMPORT VENDOR BOM
    javaPlatform { allowDependencies() }
    api(platform("g:bom:v"))

PUBLISH
    from(components["javaPlatform"])

VERIFY
    :app:dependencies
    :app:dependencyInsight
    + unit/integration/smoke tests
~~~

## 21. Official Documentation

1. Gradle — The Java Platform Plugin: https://docs.gradle.org/current/userguide/java_platform_plugin.html
2. Gradle — Platforms: https://docs.gradle.org/current/userguide/platforms.html
3. Gradle — Declaring Dependency Constraints: https://docs.gradle.org/current/userguide/dependency_constraints.html
4. Gradle — Declaring Rich Versions: https://docs.gradle.org/current/userguide/dependency_versions.html
5. Gradle — Centralizing Dependencies: https://docs.gradle.org/current/userguide/centralizing_dependencies.html
6. Gradle — Viewing and Debugging Dependencies: https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html
7. Gradle — Dependency Locking: https://docs.gradle.org/current/userguide/dependency_locking.html
8. Gradle — Dependency Verification: https://docs.gradle.org/current/userguide/dependency_verification.html
9. Gradle — Maven Publish Plugin: https://docs.gradle.org/current/userguide/publishing_maven.html
10. Gradle — Version Catalogs: https://docs.gradle.org/current/userguide/version_catalogs.html

The `current` URLs track the latest Gradle release. When applying them in a real repository, consult the documentation matching your **running Gradle Wrapper**, and verify your actual repositories, published Gradle Module Metadata, Maven BOMs, and the compatibility matrix of relevant libraries.