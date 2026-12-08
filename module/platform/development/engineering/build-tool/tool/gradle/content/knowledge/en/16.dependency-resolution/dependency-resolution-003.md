# Observing the Dependency Graph with \`dependencies\` and \`dependencyInsight\` in Gradle

## 1. Lesson Objectives

When you write `dependencies { implementation 'group:module:version' }`, you have only described the build's **request**. To construct the actual classpath, Gradle still has to look up metadata in repositories, follow **transitive dependencies**, apply constraints/rules, select the appropriate component and variant, and determine the artifacts to use.

Therefore, the `build.gradle` file **does not by itself tell the whole story** of what will appear on `compileClasspath` or `runtimeClasspath`. A library may:

- Be present even though you did not declare it directly, because it is a transitive dependency.
- Have a **selected version different from the requested version**, due to conflict resolution, constraints, platforms (BOMs), rules, or other choices.
- Appear at runtime but not at compile time, or in tests but not in app runtime.
- Appear on multiple branches of the graph while Gradle expands that branch only once in the report.
- Fail to resolve due to missing artifacts, repositories, metadata, or incompatible attributes/variants.

Two built-in Gradle CLI tools help you observe the results:

1. **`dependencies`**: views the **entire dependency tree of a configuration** (or multiple configurations in a project). Use it to answer: *“Which modules are on this classpath, through which branches do they enter, and which version was selected?”*
2. **`dependencyInsight`**: inspects **a single module or group of name-matching modules within one configuration**, explaining *who needs it* and *why Gradle selected that version/variant*. Use it to answer: *“Why is this library 1.17.1 instead of 1.11? Where did it come from?”*

This lesson belongs to Gradle's **Dependency Resolution** section, illustrated using **Groovy DSL** and a **Java 17** application. Use the project's Gradle Wrapper (`./gradlew` or `.\gradlew.bat`), not a globally installed Gradle version.

## 2. First: A Configuration Is a “View” onto the Graph

In the Java ecosystem, the `java`, `java-library`, or `application` plugins add different configurations. There is no single graph for “all dependencies of the project”:

| Configuration | Typical Purpose | Suitable for Viewing the Resolved Graph? |
| --- | --- | --- |
| `implementation` | Where libraries for main code are **declared** | Usually a dependency bucket, not for direct resolution |
| `api` | Where dependencies exposed via library API are declared | Created by `java-library`; usually not a classpath to resolve directly |
| `compileOnly` | Dependencies needed only at compile time | Declarable bucket, do not use instead of `compileClasspath` |
| `runtimeOnly` | Dependencies needed only at runtime | Declarable bucket, do not use instead of `runtimeClasspath` |
| `compileClasspath` | Files/variants needed for `compileJava` | **Yes**, resolvable in the Java plugin |
| `runtimeClasspath` | Files/variants needed to run the application | **Yes**, resolvable in the Java plugin |
| `testCompileClasspath` | Files needed to compile tests | **Yes**, when the plugin creates the test source set |
| `testRuntimeClasspath` | Files needed to run tests | **Yes**, when the plugin creates the test source set |
| `annotationProcessor` | Annotation processing tools | Usually resolvable for Java compilation |
| `buildscript classpath` | Libraries for the build script itself | **Distinct from project dependencies**; inspect with `buildEnvironment` |

In modern Gradle versions, configurations have separated roles: **declarable** (declaring), **resolvable** (computing graph/variants/artifacts), and **consumable** (providing variants to consumers). The same library can appear in two reports with **different variants** due to the attributes requested by the consumer.

A simple example:

~~~groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'commons-codec:commons-codec:1.17.1'
    runtimeOnly 'org.slf4j:slf4j-simple:2.0.16'
}
~~~

`commons-codec` is declared in `implementation` and can appear on both compile and runtime classpaths. `slf4j-simple` is declared in `runtimeOnly` and has no default reason to appear on main `compileClasspath`. Therefore:

~~~bash
./gradlew -q dependencies --configuration compileClasspath
./gradlew -q dependencies --configuration runtimeClasspath
~~~

can produce two different trees, completely by design.

**Note:** do not conclude “the dependency is missing” simply because you inspected the wrong configuration. First identify the project, task, and classpath encountering the issue.

## 3. The `dependencies` Command: Observing the Broad Picture

Basic syntax:

~~~bash
./gradlew dependencies
./gradlew -q dependencies --configuration runtimeClasspath
./gradlew -q dependencies --configuration testRuntimeClasspath
~~~

- `./gradlew dependencies`: prints the report for **configurations belonging to the targeted project**; it does not automatically scan every module in a multi-project build.
- `--configuration runtimeClasspath`: focuses on **one** configuration. This is much easier to analyze and attach to bug reports than pasting every configuration.
- `-q`: quiet mode, reducing extra Gradle log noise; graph contents still depend on dependencies and Gradle version.

If a project is named `:app`:

~~~bash
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew :app:dependencies --configuration testRuntimeClasspath
~~~

This runs the report for **module `:app`**, not the root project. When multiple modules declare a library, always specify the project path so you do not mix up graphs from different modules.

If you do not yet know which configurations exist, in modern Gradle:

~~~bash
./gradlew -q resolvableConfigurations
./gradlew :app:resolvableConfigurations
~~~

`resolvableConfigurations` helps show which configurations can be resolved along with their attributes and relationships. You do not need (and usually should not) try to resolve the `implementation` bucket directly; pick `compileClasspath` or `runtimeClasspath` as appropriate.

### 3.1. How to Read a Dependency Tree

The following example **only illustrates notation**; actual names and versions depend on the project:

~~~text
runtimeClasspath - Runtime classpath of source set 'main'.
+--- com.acme:feature-a:1.0
|    \--- com.acme:common:1.2 -> 1.4
+--- com.acme:feature-b:2.0
|    \--- com.acme:common:1.4 (*)
\--- com.acme:common:1.4
~~~

Explanation:

- Lines directly beneath `runtimeClasspath` are **direct dependencies from the configuration's perspective** or branches inherited by the configuration.
- Indented lines are transitive dependencies of an upper-level component.
- `com.acme:common:1.2 -> 1.4`: one branch requested `1.2`, but **the selected component is 1.4**.
- Marker `(*)`: the same transitive branch was already expanded elsewhere in the same report; this is **not** an error indicator or an omitted library.
- A module can appear on multiple branches. The tree prints **request paths**, while resolution usually chooses one compatible component version per module within a configuration.

Do not assume every line in the report corresponds to **a separate JAR loaded into the JVM**. There may be constraints, platforms, project components, non-JAR variants, and deduplicated repeated paths.

### 3.2. Important Annotations in the Report

| Notation | Meaning | How to Handle When Seen |
| --- | --- | --- |
| `+---`, `\---` | Branch level in the dependency tree | Follow indentation to see “who pulled it in” |
| `|` | Branch continues at a higher level | Helps trace tree structure |
| `1.11 -> 1.17.1` | Requested version differs from selected version | Use `dependencyInsight` to see **why** it was selected |
| `(*)` | Transitive subtree already expanded elsewhere | Not a missing dependency; find its first expansion |
| `(c)` | **Dependency constraint**, not a regular dependency | Find the corresponding component in the tree and check `dependencyInsight` |
| `(n)` | A dependency/configuration **not resolvable** in that display context | Check configuration/metadata; do not treat it as an available JAR |
| `FAILED` | Resolution failed for that node (when the report displays errors) | Check Gradle message and repository/coordinates/attributes |
| `No dependencies` | That configuration has no declarations/no graph to display | Check that you selected the right project and configuration |

`(c)` commonly appears due to platforms/BOMs or explicit dependency constraints. It does not mean Gradle downloaded a “constraint JAR”. `(*)` likewise does not mean Gradle skipped the dependency: it merely abbreviates printing to avoid repeating the tree.

If you see `(n)` on a non-resolvable configuration bucket, do not immediately infer a repository error; that may be the configuration's designed state.

### 3.3. The Tree Shows “What” but Not the Full “Why”

Example:

~~~text
+--- commons-codec:commons-codec:1.17.1
\--- org.apache.httpcomponents:httpclient:4.5.14
     +--- commons-codec:commons-codec:1.11 -> 1.17.1
     +--- commons-logging:commons-logging:1.2
     \--- org.apache.httpcomponents:httpcore:4.4.16
~~~

This is an **illustrative excerpt of runtimeClasspath** for the demo in Section 6, not a guarantee that every Gradle version prints identical ordering/branches. You already see that `httpclient` requested Commons Codec `1.11` and Gradle selected `1.17.1` in the graph, but you do not yet know whether there was a **constraint, force, selected-by-rule, or default conflict resolution**. That is when you move from `dependencies` to `dependencyInsight`.

## 4. The `dependencyInsight` Command: Focusing on One Module

Recommended syntax:

~~~bash
./gradlew dependencyInsight \
  --dependency commons-codec:commons-codec \
  --configuration runtimeClasspath
~~~

It can be written on one line to work in any shell:

~~~bash
./gradlew dependencyInsight --dependency commons-codec:commons-codec --configuration runtimeClasspath
~~~

`--dependency` selects the module to inspect by `group:name` or **partial name**. If you use too broad a partial name like `commons` and many modules match, the report may contain multiple results; to investigate a specific artifact, prefer `group:name`.

`--configuration` specifies the configuration you want explained. **Normally it is a required parameter**, though for some projects using the Java plugin, Gradle defaults `dependencyInsight` to `compileClasspath`. To avoid confusing compile/runtime and keep commands reproducible in CI, always **specify `--configuration` explicitly**.

Example for project `:app`:

~~~bash
./gradlew :app:dependencyInsight --dependency commons-codec:commons-codec --configuration runtimeClasspath
./gradlew :app:dependencyInsight --dependency commons-codec --configuration testRuntimeClasspath
~~~

The report answers two linked questions:

1. **What version/variant was selected?** Component/variant/attribute information and `Selection reasons`.
2. **What are the paths to that module?** Dependency paths from the consumer configuration through the requesting modules, typically shown in the reverse direction of the `dependencies` tree.

### 4.1. Different Perspectives of the Two Tools

`dependencies` roughly shows **from the configuration toward the dependencies**:

~~~text
runtimeClasspath
  \--- httpclient:4.5.14
        \--- commons-codec:1.11 -> 1.17.1
~~~

`dependencyInsight` focuses on **Commons Codec** and shows the requesters:

~~~text
commons-codec:commons-codec:1.17.1
  Selection reasons:
    - By conflict resolution: between versions 1.17.1 and 1.11

commons-codec:commons-codec:1.11 -> 1.17.1
\--- org.apache.httpcomponents:httpclient:4.5.14
     \--- runtimeClasspath

commons-codec:commons-codec:1.17.1
\--- runtimeClasspath
~~~

The snippet above is a **simplified illustrative output diagram**, not verbatim full stdout across every Gradle version. Real reports may include a variant attributes table, multiple paths, and shorthand markers. The key point is that from `dependencyInsight` you see **1.17.1 was selected due to conflict between the direct and transitive requests**.

### 4.2. Two Advanced Options

~~~bash
# When the report has too many branches:
./gradlew dependencyInsight --dependency commons-codec --configuration runtimeClasspath --single-path

# When diagnosing selected attributes/variants:
./gradlew dependencyInsight --dependency commons-codec --configuration runtimeClasspath --all-variants
~~~

- `--single-path`: displays only **one path** to the dependency. Useful for quick reading, **but it can hide other requesters**. When finding every place pulling a library in, omit this flag or re-run without it.
- `--all-variants`: requests displaying **every reportable variant**, not just the selected variant, which is helpful when investigating differences between `java-api` and `java-runtime` or attributes. For an artifact with only simple Maven POM metadata, the variant report may be less rich than for a module with Gradle Module Metadata.
- Neither flag **alters the resolved dependency version**; they adjust how the report is displayed.

When no matching module is found in the configuration, `dependencyInsight` may report that no matching dependency exists. That **does not prove the module is absent from all configurations**: check `compileClasspath`/`testRuntimeClasspath`/the right project module or look at the graph first.

## 5. How to Read “Selection reasons” in `dependencyInsight`

The strength of `dependencyInsight` is not just printing the version, but providing **selection reasons**. Exact wording can vary across Gradle versions, but key reason categories include:

| Reason | Interpretation | What to Investigate Next |
| --- | --- | --- |
| `By conflict resolution` | Multiple version requests existed for the same module; Gradle resolved the conflict | Which requesters demanded different versions? Are constraints involved? |
| `By constraint` | A dependency constraint participated in the result | Check `constraints { }`, platform/BOM, and where the constraint originates |
| `Forced` | A force rule or enforced platform affected version selection | Search build logic for `resolutionStrategy.force`/`enforcedPlatform` |
| `Selected by rule` | A resolution rule altered the default decision | Search for rules, dependency-management plugins, or component metadata logic |
| `Was requested` | The module was requested; may include a reason declared via `because` | Read the explanation in the dependency declaration |
| `By ancestor` | A strict version constraint (`strictly`) from an ancestor affected selection | Inspect rich versions and the ancestor path |
| `Rejection ...` | A version was excluded by rule/attributes/rich version | Inspect `reject`, attributes, variant compatibility |
| No extra reason | Module was simply requested directly/transitively with no special reason reported | Do not invent guesses about conflicts or forces |

**Do not assume “Gradle always picks the latest version.”** With two plain version requests, Gradle by default tends to pick the higher version via conflict resolution. However, `strictly`, platforms, forced modules, rich versions, substitutions, rules, capabilities, attributes, or incompatible versions can produce a different result. Read `Selection reasons` and dependency paths to know the exact case.

### 5.1. What Is a Dependency Constraint?

For example, a Java project might declare:

~~~groovy
dependencies {
    implementation 'commons-codec:commons-codec:1.17.1'

    constraints {
        implementation('commons-codec:commons-codec:1.17.1') {
            because 'Version tested for the application'
        }
    }
}
~~~

This snippet illustrates recording a **constraint's reason**; you do not need to duplicate both a direct dependency and a constraint in every build. If a constraint appears in the tree with `(c)`, read it as a **version selection constraint**, not a second JAR file.

A constraint **does not create a new dependency out of thin air** if nothing else requests the corresponding component; it participates in selection when the module is present in the graph. With BOMs/platforms, constraints can appear across many components.

### 5.2. `because` Makes Reports Easier to Understand

~~~groovy
dependencies {
    implementation('commons-codec:commons-codec:1.17.1') {
        because 'Align API needed with the team test suite'
    }
}
~~~

Gradle can display the reason under `Was requested` alongside the `because` text. Recording reasons is very helpful when maintainers see two versions in the graph and want to know why a dependency was declared explicitly.

### 5.3. Use `strictly` and Force with Caution

Illustrative rich version constraint example:

~~~groovy
dependencies {
    implementation('commons-codec:commons-codec') {
        version {
            strictly '1.17.1'
        }
    }
}
~~~

`strictly` expresses a stronger version-locking intent than `prefer`; if constraints cannot be satisfied simultaneously, resolution can fail instead of “picking a random version.” Do not apply `strictly` or `force` as a trick to silence every warning: sometimes the real problem is that a plugin or library is incompatible with the forced version.

A **report** helps find the cause—it is not where results are fixed; changes must be made in `dependencies`, platforms/constraints, or controlled resolution rules, after which you re-run the report.

## 6. Java 17 Demo: One Direct Dependency and One Transitive Dependency

The demo uses a transitive dependency with a known path:

- `org.apache.httpcomponents:httpclient:4.5.14` requests **`commons-codec:commons-codec:1.11`** via Maven metadata.
- The build simultaneously declares **`commons-codec:commons-codec:1.17.1`** directly.
- With simple default configuration, Gradle selects **1.17.1** for the Commons Codec module in the demo's `runtimeClasspath`; `dependencyInsight` shows the paths and selection reasons.

`httpclient` 4.5.14 is a long-standing library line, used here **to illustrate transitive version metadata**, not as advice on picking a modern HTTP client for production apps. In real systems, select libraries and versions based on support, compatibility, and organizational security review.

### 6.1. Project Structure

~~~text
dependency-graph-demo/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
└── src/
    └── main/
        └── java/
            └── demo/
                └── App.java
~~~

This is the structure of a **project that already has a Gradle Wrapper**. The four Wrapper files are not empty placeholders: they must be generated properly by Gradle Wrapper using a Gradle version compatible with the JDK.

### 6.2. `settings.gradle`

~~~groovy
rootProject.name = 'dependency-graph-demo'
~~~

### 6.3. `build.gradle`

~~~groovy
plugins {
    id 'application'
}

repositories {
    mavenCentral()
}

dependencies {
    // Direct dependency, used by Java source and runtime.
    implementation 'commons-codec:commons-codec:1.17.1'

    // This module pulls in Commons Codec 1.11 via transitive metadata.
    implementation 'org.apache.httpcomponents:httpclient:4.5.14'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

application {
    mainClass = 'demo.App'
}
~~~

**Execution prerequisites:** the project has a Java 17 toolchain (discovered by Gradle or configured with a provisioning resolver), a compatible Gradle Wrapper, and access to Maven Central. `application` is a Gradle core plugin and needs no separate version. Both dependencies are Maven coordinates for the **application project**, not plugin or build script dependencies.

### 6.4. `src/main/java/demo/App.java`

~~~java
package demo;

import java.nio.charset.StandardCharsets;
import org.apache.commons.codec.binary.Hex;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        String source = args.length == 0 ? "Gradle" : args[0];
        byte[] data = source.getBytes(StandardCharsets.UTF_8);
        System.out.println("hex=" + Hex.encodeHexString(data));
    }
}
~~~

This is a **complete Java 17 program**. Public class `App` lives in `App.java` and package directory `demo`. `Hex` comes from `commons-codec`. If you invoke `javac` from the terminal without supplying the Commons Codec JAR on the classpath, the compiler reports missing `org.apache.commons.codec.binary.Hex`; Gradle provides the JAR via `implementation`.

If you already downloaded the Commons Codec JAR locally and want to run outside Gradle, the conceptual equivalent commands are:

~~~bash
# Example: CODEC_JAR points to the downloaded commons-codec-1.17.1.jar file.
javac -cp "$CODEC_JAR" -d out src/main/java/demo/App.java
java -cp "out:$CODEC_JAR" demo.App
~~~

The Unix command above requires a valid `CODEC_JAR` environment variable. Windows uses `;` instead of `:` as the classpath separator. Because Gradle manages dependencies automatically, running via the Wrapper below is simpler and avoids manual classpath handling.

### 6.5. Running the Application

~~~bash
./gradlew -q run
./gradlew -q run --args='Hi'
~~~

Output printed by `demo.App` respectively:

~~~text
hex=477261646c65
~~~

and:

~~~text
hex=4869
~~~

`Gradle` has UTF-8 bytes `47 72 61 64 6c 65` (hex), and `Hi` is `48 69`. This is the deterministic program output for those two ASCII inputs, **not the entirety of Gradle's logs**. The `run` task is created by the `application` plugin, and `--args` passes application arguments to `main(String[] args)`.

Windows PowerShell:

~~~powershell
.\gradlew.bat -q run
.\gradlew.bat -q run --args="Hi"
~~~

If the project lacks a JDK 17 toolchain or network is blocked when dependencies are not cached, Gradle can fail before running Java; that is an environment/dependency resolution issue, not a discrepancy between the two stdout lines.

### 6.6. Printing the Runtime Tree and Cross-Checking

~~~bash
./gradlew -q dependencies --configuration runtimeClasspath
~~~

In the actual report you will find (line/branch order may vary):

~~~text
commons-codec:commons-codec:1.17.1
org.apache.httpcomponents:httpclient:4.5.14
  \--- commons-codec:commons-codec:1.11 -> 1.17.1
~~~

These are **representative lines**, not a verbatim copy of the full tree. Other HttpClient dependencies like `httpcore` and `commons-logging` may also appear. The goal is to see:

1. The direct request for Commons Codec **1.17.1**.
2. The transitive request for Commons Codec **1.11** via HttpClient.
3. **Selected version 1.17.1** in the inspected configuration.

Do not assume `compileClasspath` will print a tree **identical** to `runtimeClasspath`: Gradle selects variants/attributes according to compile or runtime goals. For artifacts with only Maven POMs and no complex variants, the basic graph may look similar; still verify the exact configuration relevant to your error.

### 6.7. Using `dependencyInsight` to Find the Reason

~~~bash
./gradlew -q dependencyInsight --dependency commons-codec:commons-codec --configuration runtimeClasspath
~~~

What to look for in the report:

- Selected component: `commons-codec:commons-codec:1.17.1`.
- `Selection reasons` showing a reason related to **conflict resolution** among version requests, absent extra rules/constraints.
- Two request paths: one from `runtimeClasspath` via the direct declaration, and one via `org.apache.httpcomponents:httpclient:4.5.14` with version `1.11 -> 1.17.1`.
- The variant attributes table (if displayed by Gradle), helping show that the selected variant matches `java-runtime`/consumer attributes.

Key conclusion: **`dependencies` helps locate where a module appears, while `dependencyInsight` tells you why that version was selected.** When changing a dependency, re-run both before and after to verify the impact.

### 6.8. Experimenting on Your Own

Only in a **copy of the demo**:

1. Remove the line `implementation 'commons-codec:commons-codec:1.17.1'`.
2. Run `./gradlew dependencyInsight --dependency commons-codec --configuration runtimeClasspath` and `./gradlew dependencies --configuration runtimeClasspath`.
3. With no higher request remaining, Commons Codec **1.11** from HttpClient is normally selected (based on the demo's current metadata). Observe whether the conflict reason still appears.
4. Re-add the direct `1.17.1` declaration and compare.

**Do not turn this experiment's outcome into a downgrade recommendation.** A transitive library specifying an old version in its POM does not mean that version is safe or suitable for production systems. Use reports to understand, while version policy depends on compatibility and security reviews.

## 7. Finding the Right Dependency in a Multi-Project Build

Suppose you have:

~~~text
multi-build/
├── settings.gradle
├── build.gradle
├── app/build.gradle
└── library/build.gradle
~~~

`settings.gradle`:

~~~groovy
rootProject.name = 'multi-build'
include 'app', 'library'
~~~

`app/build.gradle` may contain:

~~~groovy
plugins {
    id 'application'
}

dependencies {
    implementation project(':library')
}
~~~

In a multi-project build, `:app` and `:library` have **separate configurations and dependency graphs**. Commands must target the right module:

~~~bash
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew :app:dependencyInsight --dependency commons-codec --configuration runtimeClasspath
./gradlew :library:dependencies --configuration runtimeClasspath
~~~

These are **example task paths**, not a complete build demo; both modules must be declared with appropriate plugins and repositories. A dependency from `:library` can affect `:app:runtimeClasspath` through variants/project dependencies. However, do not deduce that all internal library dependencies appear on `:app:compileClasspath`: `api` versus `implementation` and variant metadata control consumer visibility.

### 7.1. The Root Report Does Not Scan Every Module

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

Running from root only requests the report for the project in the invocation context (typically root). If root only holds conventions/configuration, it may not have a `runtimeClasspath` like a Java module. **A “configuration not found” error at root does not prove module `:app` lacks that configuration.** Use `:app:dependencies` or target the right project.

### 7.2. Task Paths Differ from Project Dependency Paths

- `:app:dependencies`: Gradle report task inside module `:app`.
- `implementation project(':library')`: dependency referencing outputs/variants of another module.
- `pluginManagement.includeBuild('build-logic')`: mechanism to resolve plugins from an included build, **not project dependency `:library`**.

When the graph shows `project :library`, understand it as a **project component**. What it provides depends on the selected variant, not a Maven `group:name:version` coordinate in the exact same manner as an external dependency.

## 8. When to Use `compileClasspath`, `runtimeClasspath`, and `testRuntimeClasspath`?

Symptoms point to the right configuration:

| Symptom | Configuration to Inspect First | Why? |
| --- | --- | --- |
| `javac` reports missing package/type | `compileClasspath` | Compiler needs API/classes during compilation |
| `java.lang.NoClassDefFoundError` when running app | `runtimeClasspath` | Running JVM needs appropriate runtime implementation |
| Test compilation reports missing JUnit/assertion API | `testCompileClasspath` | Test sources must be compiled |
| Test run lacks engine/service | `testRuntimeClasspath` | Test runtime needs engine/implementation |
| Annotation processor does not run | `annotationProcessor` | Separate processor path |
| App has multiple logging providers | `runtimeClasspath` | Duplicate logging bindings/implementations usually surface at runtime |
| Dependency issue on an Android variant | Configuration per build type/flavor, e.g., `debugRuntimeClasspath` | Android Gradle Plugin creates graphs per variant |
| Dependency issue on a Kotlin Multiplatform target | Configuration per target/source set created by the plugin | A single shared JVM `runtimeClasspath` does not always exist |

Do not force a Java plugin answer onto Android/KMP by assuming configuration names are always identical. Check `resolvableConfigurations`, plugin-created tasks, or the corresponding plugin documentation.

### 8.1. A Dependency Can Be “Hidden” in a Scope You Didn't Check

If `implementation` contains Commons Codec, it will not appear in `annotationProcessor`. If `testImplementation` contains a test library, the main source's `runtimeClasspath` normally will not contain it. That is proper dependency boundary isolation, not Gradle forgetting to resolve.

### 8.2. Why `api` and `implementation` Affect Consumers

With `java-library`, `api` indicates dependencies that must be exposed in the library's **compile API**. `implementation` indicates internal implementation details. If `:app` depends on `:library`, dependencies published via different variants can affect the app's compile and runtime graphs differently. Use `:app:dependencies --configuration compileClasspath` and its runtime counterpart to inspect from the **actual consumer's perspective**.

## 9. Reading Variants/Attributes in `dependencyInsight`

Modern Gradle uses **variant-aware resolution**. A component can publish multiple variants, such as for Java API or Java runtime. Gradle matches the **attributes** requested by the consumer against attributes provided by the producer.

In the `dependencyInsight` report, you may see a table similar to:

~~~text
Variant runtime:
  | Attribute Name           | Provided    | Requested   |
  |--------------------------|-------------|-------------|
  | org.gradle.usage         | java-runtime| java-runtime|
  | org.gradle.category      | library     | library     |
~~~

This is a **minimal table simulation**, not a promise that every dependency exposes exactly these two attributes. For plain Maven POM modules, Gradle infers variants; Gradle Module Metadata can contain richer variants.

When reporting “No matching variant” or “Ambiguous variants”, **changing only the version** sometimes does not solve it. You need to:

1. Identify the consumer configuration and its requested attributes.
2. Identify the variants provided by the producer.
3. Run `dependencyInsight --all-variants` if the component resolves far enough to display.
4. Inspect the plugin/model setting attributes, target JVM version, usage, category, and capabilities.
5. Adjust the producer/consumer model or choose a compatible dependency; do not arbitrarily disable attribute matching.

**`--all-variants` is a reporting mode**, not a way to force Gradle to use every variant. Report formatting can vary by Gradle version and actual metadata.

## 10. BOM, Platform, and Constraints in the Graph

Not every node shown represents a JAR. `platform(...)` or `constraints` can introduce **version constraints** into resolution.

Snippet example:

~~~groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'commons-codec:commons-codec:1.17.1'

    constraints {
        implementation('commons-codec:commons-codec:1.17.1') {
            because 'Keep version verified compatible by the team'
        }
    }
}
~~~

This is not a practical scenario requiring both a direct dependency and a constraint for the same version; it helps you recognize `(c)` in reports. When using a BOM:

~~~groovy
// Snippet placed in the project's dependencies {}:
implementation platform('org.springframework.boot:spring-boot-dependencies:3.4.0')
~~~

This is a **platform syntax example**; it does not mean merely declaring a BOM downloads every Spring Boot library or automatically adds starters. Gradle uses the platform's constraints/metadata when corresponding dependencies are requested; they can appear in the tree with the `(c)` annotation.

When you see version arrows change after adding a platform, use `dependencyInsight` to identify `By constraint`, `Forced`, or another reason. If you choose `enforcedPlatform` instead of `platform`, the version requirement can be stronger and affect library consumers; understand your version policy before applying it.

## 11. Observing Buildscript Dependencies and Plugin Dependencies

`./gradlew dependencies` in a Java project reports **project configurations**. It **is not** a report of the classpath Gradle uses to run every plugin.

For the buildscript classpath:

~~~bash
./gradlew buildEnvironment
./gradlew :app:buildEnvironment
~~~

`buildEnvironment` shows the build script dependencies of the corresponding project, especially dependencies added to `buildscript { dependencies { classpath ... } }`. Do not invoke `dependencyInsight --configuration runtimeClasspath` to ask “why was a plugin binary loaded?” if that module only exists on the plugin/buildscript classpath.

External plugins declared in:

~~~groovy
plugins {
    id 'com.gradleup.shadow' version '9.6.1'
}
~~~

are resolved by Gradle via **plugin ID, marker/implementation, and `pluginManagement`**, not via the app's `implementation`. You may need to inspect plugin repositories, plugin resolution rules, or included builds; `buildEnvironment` may not represent every plugin resolution identically to a `classpath` declared directly by the build script.

When investigating security/compatibility, distinguish **app runtime dependencies** from **dependencies used to execute the Gradle build** because their scopes and lifecycles differ.

## 12. Common Issues and Troubleshooting Workflow

| Symptom | Report Clue | Diagnostic Direction |
| --- | --- | --- |
| Module missing from `dependencies` | Wrongly picked `compileClasspath`, root project, or configuration without the library | Identify the right source set, project path, and configuration |
| Older version shown changed | Line `1.11 -> 1.17.1` | Use `dependencyInsight` to check conflict/constraint/force |
| See `(*)` | Branch already expanded elsewhere | Do not mark as error; find its first occurrence |
| See `(c)` | Constraint/platform in the graph | Do not treat as a JAR; check reason/constraint origin |
| See `(n)` | Dependency or configuration not resolvable | Check configuration role and metadata status |
| See `FAILED` | Artifact/module/metadata resolution failed | Check repository, coordinates, connectivity, auth, variants, and error message |
| `dependencyInsight` returns no match | Name mismatch or absent from that configuration | Use exact `group:name` and switch to the right configuration/project |
| `--single-path` shows only one requester | Report restricted by flag | Re-run without `--single-path` |
| Selected version lower than expected | `strictly` constraint, forced rule, alignment, metadata/variants | Check `Selection reasons` and version constraints |
| App compiles but fails at runtime with class error | Compile/runtime graphs differ | Compare `compileClasspath` vs. `runtimeClasspath` |
| Root report empty while `:app` has libs | Root is not a Java module | Use `:app:dependencies` |
| Buildscript finds JAR but app cannot import it | Two different classpaths | Declare the dependency in the right project configuration |
| Network error on first report | Gradle must resolve metadata/artifacts | Check proxy, repositories, credentials, and cache policy |
| `--offline` fails even though another build ran | Cache lacks all required modules/metadata | Avoid offline or populate the cache completely |
| `--refresh-dependencies` does not fix error | Undeclared dependency, wrong plugin ID, variant mismatch | Fix declaration/root cause instead of just refreshing |
| Output differs between dev/CI machines | Dynamic versions, dependency lock, different plugins/repos/caches | Compare Wrapper/JDK/Gradle config and locking |
| “Unsafe configuration resolution” warning | Build logic resolves another project out of scope/too early | Use project dependencies/cross-project modeling via supported APIs |

A quick triage flow when an error occurs:

~~~text
1. Is the error in app, test, annotation processor, plugin, or buildscript?
         |
         v
2. Which project path? (:app, :library, root...)
         |
         v
3. Which resolvable configuration?
         |
         v
4. dependencies --configuration <name>
         |
         v
5. Find module/arrow/(c)/(n)/FAILED
         |
         v
6. dependencyInsight --dependency group:name --configuration <name>
         |
         v
7. Identify requesters + selected version + selection reason
         |
         v
8. Fix the build model and re-verify before/after
~~~

Do not change a dependency version merely because you see a `->` arrow. The arrow shows that the selected result differs from a request; it may be completely intended behavior, or it may be a conflict that needs resolving based on actual compatibility requirements.

## 13. Dependency Graph Reporting for PRs/CI

When a PR updates an important library, a concise report should answer:

- **Project/variant/configuration** under review, e.g., `:app:runtimeClasspath`.
- **Target module**: `group:name`.
- **Requested versions** and **selected version**.
- **Requesters**: direct dependency or via which modules.
- **Selection reason**: conflict, constraint, forced, rule, reject, or variant.
- **Compile/runtime/test impact** if the configuration changes.
- **Gradle Wrapper version** and repository/lockfile if results depend on environment.
- **How to verify**: `dependencies` and `dependencyInsight` commands sufficient to reproduce.

On Unix, when saving a report to a file, you can use shell redirection:

~~~bash
./gradlew -q :app:dependencies --configuration runtimeClasspath > runtime-dependencies.txt
./gradlew -q :app:dependencyInsight --dependency commons-codec --configuration runtimeClasspath > codec-insight.txt
~~~

This example is for a **multi-project build with module `:app`**; for a single-project demo, omit `:app:`. Do not treat a text output file containing only a report as a version-locking manifest. For reproducible builds, consider **dependency locking**, dependency verification, and reviewed constraints/platforms rather than relying on text output from a single run.

### 13.1. Build Scan for Large Graphs

Gradle can generate a **Build Scan** with `--scan` to make large dependency graphs easier to search in a browser:

~~~bash
./gradlew :app:dependencies --configuration runtimeClasspath --scan
~~~

Build Scans may upload build metadata to an external service; **only use when permitted by your project's security policy**. If unauthorized or unwilling to share externally, local CLI reports are sufficient for most analysis. Scan contents and URLs depend on environment/plugins; never fabricate Scan links in bug reports.

## 14. Known Limitations of the Two Reports

**`dependencies` and `dependencyInsight` are observation tools**, not a guarantee that the dependency is loaded successfully by the Java classloader when running the application. Additional caveats to handle:

1. **Artifact vs. component:** the report describes dependency resolution, yet a component can have multiple artifacts or variants; actual files on the classpath depend on tasks and attributes.
2. **Dynamic versions:** `1.+` or version ranges can yield different results over time and across caches; the report is a snapshot of that resolution run.
3. **Resolution rules:** component substitution, dependency constraints, forced versions, capabilities, or metadata rules can change results away from “highest version.”
4. **Build logic vs. app:** plugin/buildscript dependencies differ from the app classpath.
5. **Custom configurations:** Android/KMP/Scala/Kotlin/Gradle distribution plugins have their own configurations beyond `compileClasspath`/`runtimeClasspath`.
6. **Report side effects:** report tasks can trigger dependency resolution and repository access; do not invoke them eagerly at the top level of `build.gradle` or resolve another project's configuration from a task action.
7. **Conflicting capabilities/variants:** sometimes the problem is not the version, but multiple components providing the same capability or no matching variant.

If you need to know the **specific JAR file** consumed by a task, inspect the task classpath via APIs/IDE or plugin-specific reports. Do not turn every resolution question into “opening `~/.gradle/caches`”, because physical cache directories cannot explain why a configuration selected a version.

## 15. Practice Exercises with Suggested Answers

### Exercise A — Reading the Arrow

Given the line:

~~~text
commons-codec:commons-codec:1.11 -> 1.17.1
~~~

Question: which version was requested, and which version was selected? **Answer:** 1.11 was requested, and 1.17.1 was selected **in the observed graph**. You cannot conclude the exact reason yet without reading `dependencyInsight`.

### Exercise B — Why Is `(*)` Shown?

~~~text
+--- com.example:first:1.0
|    \--- com.example:shared:2.0
\--- com.example:second:1.0
     \--- com.example:shared:2.0 (*)
~~~

`(*)` means Gradle does not re-expand a duplicate subtree, **not that the second module is missing the shared dependency**. To analyze origins, run `dependencyInsight` for `com.example:shared`.

### Exercise C — Choosing the Right Configuration

The `test` task cannot find the JUnit Jupiter engine at runtime, while `compileJava` succeeds without error. You should inspect `testRuntimeClasspath` first, not just `compileClasspath`. If main Java sources are missing a class, inspect `compileClasspath` first.

### Exercise D — Keeping One Path or All Paths?

`--single-path` is handy when a report has hundreds of requesters and you only need one brief example. To find every place pulling in a dependency, **omit this flag**. For modules with overlapping names, use `--dependency group:name`.

### Exercise E — Testing Conflict in the Demo

Run:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency commons-codec --configuration runtimeClasspath
~~~

Note the direct `1.17.1` and transitive `1.11`. Then in the demo project remove direct `1.17.1`, run again, and compare the selected version and selection reasons. Do not perform downgrade experiments on production without verifying compatibility and security.

### Exercise F — Does `(c)` Download a JAR?

You see `commons-codec:commons-codec:{strictly 1.17.1} -> 1.17.1 (c)`. What have you learned? **It is a constraint** participating in selection; it does not imply there is a second JAR dedicated solely to the constraint. Find the real dependency and check `dependencyInsight`.

### Exercise G — `buildEnvironment` vs. `runtimeClasspath`

If `build.gradle` uses SnakeYAML via `buildscript.classpath` but the Java app has no dependency on SnakeYAML, does it automatically appear on `runtimeClasspath`? **No.** Run `buildEnvironment` to view the buildscript graph, and `dependencies --configuration runtimeClasspath` to view the app runtime graph.

### Exercise H — Multi-Project

Root contains `:app` and `:library`. Running `./gradlew dependencies --configuration runtimeClasspath` at root fails to find the configuration. Should you delete the cache? **No.** Run `./gradlew :app:dependencies --configuration runtimeClasspath`, because root may not apply the Java plugin.

## 16. Self-Investigation Checklist

1. Use the repository's **Gradle Wrapper** and note the Gradle version when comparing environments.
2. Identify the failing module/project, then select the right **resolvable configuration** (compile/runtime/test).
3. Run `dependencies --configuration ...` to locate direct modules, transitive modules, version arrows, and annotations.
4. Remember `(*)` is an abbreviated subtree; `(c)` is a constraint; `(n)` is not resolvable.
5. Run `dependencyInsight --dependency group:name --configuration ...` to see requesters and selection reasons.
6. Use `--single-path` to condense or `--all-variants` to inspect variants when appropriate.
7. Do not assume “Gradle always picks the latest” when constraints, platforms, rules, forced versions, or variants exist.
8. In multi-project builds, target `:app:dependencies` rather than running the root report out of habit.
9. For script/plugin classpaths, check `buildEnvironment`/plugin resolution instead of only app `runtimeClasspath`.
10. When updating dependencies, **compare before and after**, run compile/tests, and review security and reproducibility.
11. Do not delete caches or force versions arbitrarily based solely on an arrow in a report.
12. Include the exact command and configuration in bug reports; avoid uploading Build Scans if data policies prohibit it.

## Official References

- [Gradle User Manual — Viewing Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): `dependencies`, `(*)`/`(c)`/`(n)` markers, `dependencyInsight`, `--single-path`, and `--all-variants`.
- [Gradle User Manual — Declaring Dependencies](https://docs.gradle.org/current/userguide/declaring_dependencies_basics.html): module/project/file dependencies, transitive dependencies, and `because`.
- [Gradle User Manual — Creating Dependency Configurations](https://docs.gradle.org/current/userguide/declaring_configurations.html): declarable/resolvable/consumable roles and Java plugin configurations.
- [Gradle User Manual — Dependency Constraints and Conflict Resolution](https://docs.gradle.org/current/userguide/dependency_constraints_conflicts.html): constraints, version conflicts, and component selection.
- [Gradle User Manual — Command-Line Interface](https://docs.gradle.org/current/userguide/command_line_interface.html): reporting tasks, `--configuration`, and CLI usage.
- [Gradle User Manual — Variant Selection](https://docs.gradle.org/current/userguide/variant_aware_resolution.html): attributes, capabilities, and selection.
- [Apache HttpClient 4.5.14 — Dependencies](https://hc.apache.org/httpcomponents-client-4.5.x/current/httpclient/dependencies.html): transitive `commons-codec:1.11` metadata used for the demo.
