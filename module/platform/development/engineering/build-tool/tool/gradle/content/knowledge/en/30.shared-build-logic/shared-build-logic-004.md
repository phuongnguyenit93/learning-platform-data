# Included Build `build-logic` and Internal Plugin Development Mechanism in Gradle

## 1. Objectives and context

This article belongs to the **Shared Build Logic** group of the **Gradle Build Tool** topic. When a repository has multiple Java modules, copying `java.toolchain`, UTF-8 encoding, JUnit, Checkstyle, JaCoCo, and publishing policies into each `build.gradle.kts` file quickly leads to drift across modules. Putting everything into root `subprojects { ... }` is also suboptimal: modules struggle to declare their own policies, configurations across projects become cross-coupled, and testing build logic is hard to isolate.

A **convention plugin** is a named plugin that packages shared build conventions and is applied explicitly by each module via `plugins { id("...") }`. A common way to develop internal plugins is placing plugin code in an **included build** named `build-logic`, declared in root Settings via `pluginManagement { includeBuild("build-logic") }`. Gradle builds the plugin from source inside the composite build and uses it when configuring modules; there is no need to publish to Maven just to use it within the same repository.

This lesson provides two paths:

1. **Precompiled Kotlin DSL script plugin:** most convenient for Java/Tests conventions, with a complete Java 17 + JUnit Jupiter example and exact stdout.
2. **Binary plugin in Java:** suited for complex task types and extensions/APIs, with an example of `Plugin<Project>`, `@TaskAction`, and a functional test using Gradle TestKit.

After this lesson, you should understand the differences among **subproject**, **included build**, **`buildSrc`**, **plugin repositories**, and **application dependencies**; be able to build/test/reuse internal plugins, configure tasks lazily, use Configuration Cache, and diagnose plugin resolution errors.

## 2. Shared build logic: the options

| Implementation approach | Suitable for | Risks/limitations |
| --- | --- | --- |
| Copy configuration into each module | Small project, little duplication | Version/policy drift |
| `apply(from = "shared.gradle.kts")` | Legacy/experimental scripts | Discouraged in large systems, lacks some Kotlin DSL accessors |
| `buildSrc` | Single-repo internal logic needing quick setup | Gradle adds it to the whole build's classpath; edits can force many projects to reconfigure |
| **Included build `build-logic`** | Independently organized/tested convention plugins | Requires `includeBuild`, separate Settings and repositories |
| Published binary plugin | Shared across multiple repositories/teams, needs separate version/release | Must manage markers, publishing, compatibility/security |

`build-logic` is an **ordinary directory name by convention**; Gradle does not auto-detect it. `buildSrc` is the special directory Gradle automatically locates and compiles before configuring the main build.

### 2.1. Conceptual comparison

~~~text
Multi-project root build:
  include(":library")
  include(":app")
    -> subprojects sharing one Settings/build tree

Composite build:
  pluginManagement { includeBuild("build-logic") }
    -> build-logic is a separate Gradle build,
       with its own settings.gradle.kts and build.gradle.kts

buildSrc:
  directory named buildSrc auto-detected by Gradle
    -> does not need includeBuild in settings
~~~

### 2.2. Do not confuse `include` with `includeBuild`

~~~kotlin
include(":build-logic")
~~~

creates a **subproject**, which does not provide a plugin build through plugin resolution.

~~~kotlin
pluginManagement {
    includeBuild("build-logic")
}
~~~

specifies an **included plugin build** for `plugins {}` in project build scripts. For internal plugins, this is the explicit approach, avoiding reliance on command-line `--include-build`, which is not the most reliable option for unpublished plugin IDs in the modern plugin DSL.

## 3. Complete lab architecture

The lab uses a multi-module root with project `:library` and an independent included build:

~~~text
build-logic-demo/
├── settings.gradle.kts
├── build-logic/
│   ├── settings.gradle.kts
│   ├── build.gradle.kts
│   └── src/main/kotlin/
│       └── acme.java-library-conventions.gradle.kts
├── library/
│   ├── build.gradle.kts
│   └── src/
│       ├── main/java/demo/Greeting.java
│       └── test/java/demo/GreetingTest.java
├── gradlew
├── gradlew.bat
└── gradle/wrapper/
    ├── gradle-wrapper.jar
    └── gradle-wrapper.properties
~~~

Requirements: the repo's Gradle Wrapper must be recent enough for Kotlin DSL/precompiled script plugins and Java toolchains, JDK 17 must be available/provisionable, and Maven Central or an approved mirror must be reachable to resolve JUnit. If starting in an empty folder, generate the Wrapper per project policy; **never use a wrapper JAR/checksum of unknown origin**.

The root does not need a `build.gradle.kts` for this lab since there is no special root project configuration. Large systems may add a root file to declare reporting/aggregation tasks, without using `subprojects` to force policies onto all modules.

## 4. Root `settings.gradle.kts`

Create `build-logic-demo/settings.gradle.kts`:

~~~kotlin
pluginManagement {
    // Provides plugins from source located in the included build.
    includeBuild("build-logic")

    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}

rootProject.name = "build-logic-demo"

include(":library")
~~~

Explanation:

- `pluginManagement` appears at the top of the Settings script as required by Gradle.
- `includeBuild("build-logic")` brings the plugin build into **plugin resolution**.
- `pluginManagement.repositories` is for plugin artifacts/markers; it does not automatically provide repositories for Java/JUnit dependencies.
- `include(":library")` is an ordinary Java module, completely distinct from an included build.
- Relative source paths are resolved from the root containing Settings, independent of absolute paths on a developer's machine.

**Do not replace `includeBuild("build-logic")` with `include(":build-logic")`** and then wonder why `plugins { id("acme.java-library-conventions") }` reports not found.

## 5. `build-logic/settings.gradle.kts`

Create the Settings file of the included build:

~~~kotlin
pluginManagement {
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}

rootProject.name = "build-logic"
~~~

An included build has **independent Settings**; root `pluginManagement` or `dependencyResolutionManagement` settings are not automatically inherited here. If build logic needs a private repository to download external plugin implementations, configure it in the appropriate context or use organization-approved conventions/enterprise settings.

An included build can be invoked on its own to inspect:

~~~bash
./gradlew -p build-logic tasks --console=plain
~~~

The command uses the Gradle Wrapper at the root, pointing the project directory to `build-logic`. An included build **is not** a subproject of the root even though task names can be referenced via included-build task paths in certain operations.

## 6. `build-logic/build.gradle.kts`

Minimal file for a precompiled Kotlin DSL plugin:

~~~kotlin
plugins {
    `kotlin-dsl`
}

repositories {
    gradlePluginPortal()
    mavenCentral()
}
~~~

`kotlin-dsl` is the plugin that compiles `.gradle.kts` files in `src/main/kotlin` into plugin classes/descriptors that can be applied by ID. You do not need to manually declare `implementationClass` when writing a **precompiled script plugin**, because Gradle generates the plugin class and ID based on the source file.

`repositories` in this build resolve **plugin build dependencies**; they do not automatically add `mavenCentral` to `:library`. If the `kotlin-dsl` plugin fails to resolve or the Gradle Plugin Portal is unavailable in CI, check plugin management and official mirrors rather than grabbing random JARs.

## 7. Creating the Java 17 convention plugin

Create the file:

`build-logic/src/main/kotlin/acme.java-library-conventions.gradle.kts`

~~~kotlin
import org.gradle.api.tasks.compile.JavaCompile
import org.gradle.api.tasks.testing.Test
import org.gradle.jvm.toolchain.JavaLanguageVersion

plugins {
    `java-library`
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.withType<JavaCompile>().configureEach {
    // Java source/UTF-8, including Vietnamese literals.
    options.encoding = "UTF-8"

    // Java API and class-file target Java 17.
    options.release.set(17)
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()

    testLogging {
        events("passed", "skipped", "failed")
    }
}
~~~

This is a **standalone and complete precompiled project script plugin**. The file has the `.gradle.kts` suffix, not a Java/Kotlin source class. Gradle derives the plugin ID:

~~~text
Source filename:
acme.java-library-conventions.gradle.kts

Plugin ID:
acme.java-library-conventions
~~~

A plugin ID should not collide with core plugins or start with `org.gradle`. Choose your team's namespace to reduce collisions with external plugins.

### 7.1. Policies applied by the plugin

- Applies `java-library` to the consumer project.
- Configures `java.toolchain` for Java 17.
- Sets compiler `options.encoding="UTF-8"`.
- Sets `options.release.set(17)` to constrain Java API/bytecode target.
- Configures `Test` tasks to use JUnit Platform.
- Configures test events on the console.

**No JUnit dependency is included here**: `useJUnitPlatform()` does not automatically add JUnit Jupiter API/engine/launcher. The module must declare JUnit, or a separate convention plugin must manage test dependencies.

### 7.2. How accessors are generated

Because the precompiled plugin has:

~~~kotlin
plugins {
    `java-library`
}
~~~

Gradle can generate Kotlin DSL type-safe model accessors for the Java extension/tasks/configurations from plugins declared early in the `plugins` block. If replaced with:

~~~kotlin
apply(plugin = "java-library")
~~~

inside the script body, the statically generated accessors do not match those created when the plugin is in the `plugins` block. When accessors are unavailable, use typed APIs like `extensions.getByType<JavaPluginExtension>()`/`tasks.named(...)`/`tasks.withType(...)` rather than assuming extensions will appear automatically.

In a **Java binary plugin**, there are no Kotlin DSL extension accessors; use the Java Gradle API directly.

### 7.3. Lazy configuration

`tasks.withType<JavaCompile>().configureEach` applies to existing tasks and tasks registered later without forcing immediate realization of all tasks during configuration. Likewise, `tasks.named` and `tasks.register` are better than indiscriminate eager creation/configuration. The goal is a small, testable policy compatible with Gradle configuration avoidance.

## 8. Consumer module applying the plugin

Create `library/build.gradle.kts`:

~~~kotlin
plugins {
    id("acme.java-library-conventions")
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation(platform("org.junit:junit-bom:5.10.2"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}
~~~

`library` **does not need to apply `java-library` again**, because the convention plugin already did so. Nor does it need to copy toolchain/encoding/release or `useJUnitPlatform()`.

JUnit 5 BOM `5.10.2` is a fixed illustrative version, not a claim of being the latest. Real teams should manage versions/mirrors per policy. Maven Central here is for resolving JUnit in the module, not for publishing the internal plugin.

### 8.1. Why omit the version when applying an internal plugin?

~~~kotlin
plugins {
    id("acme.java-library-conventions")
}
~~~

The plugin comes from a **source included build** already registered in Settings; there is no need for `version "1.0.0"` in the module. Only when a plugin is published in binary form to a repository shared across projects/repositories do consumers need appropriate version/resolution policies.

### 8.2. Do not use `implementation(project(":build-logic"))`

~~~kotlin
dependencies {
    implementation(project(":build-logic"))
}
~~~

makes no sense for this example: `build-logic` is an **included build/plugin provider**, not a Java application library subproject. Adding a plugin JAR to application `implementation` also does not replace applying the plugin in `plugins {}` during the configuration phase.

## 9. Java 17 example with exact stdout

### 9.1. `library/src/main/java/demo/Greeting.java`

~~~java
package demo;

public final class Greeting {
    private Greeting() {
    }

    public static String message(String name) {
        return "Xin chào, " + name + "!";
    }

    public static void main(String[] args) {
        System.out.println(message("Lan"));
    }
}
~~~

This Java class has no external library dependencies; `message("Lan")` returns the exact string and `main` prints one line.

### 9.2. `library/src/test/java/demo/GreetingTest.java`

~~~java
package demo;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class GreetingTest {
    @Test
    void hasVietnameseGreeting() {
        assertEquals(
            "Xin chào, Lan!",
            Greeting.message("Lan")
        );
    }
}
~~~

There is one `@Test` method using JUnit Jupiter. The Gradle Java Library plugin prepares test classes/resources; the convention plugin configures JUnit Platform; `library/build.gradle.kts` supplies the JUnit API/engine/launcher.

## 10. Full run commands

At the `build-logic-demo/` root.

**Linux/macOS:**

~~~bash
./gradlew :library:clean :library:test --console=plain
./gradlew :library:classes --console=plain
java -cp library/build/classes/java/main demo.Greeting
~~~

**Windows PowerShell:**

~~~powershell
.\gradlew.bat :library:clean :library:test --console=plain
.\gradlew.bat :library:classes --console=plain
java -cp library\build\classes\java\main demo.Greeting
~~~

**Exact stdout printed by Java `main`:**

~~~text
Xin chào, Lan!
~~~

The JUnit test is expected to pass with one test method. Gradle logs do not have a fixed string across versions/caches/OSes, so do not fabricate a specific `BUILD SUCCESSFUL` transcript. Check task outcomes, test reports, and Java stdout.

### 10.1. Running plain `javac`/`java` to verify Java source

Because the production code only uses JDK 17, it can also be compiled standalone:

~~~bash
mkdir -p out
javac -encoding UTF-8 --release 17 \
  -d out library/src/main/java/demo/Greeting.java
java -cp out demo.Greeting
~~~

**Stdout:**

~~~text
Xin chào, Lan!
~~~

Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force out | Out-Null
javac -encoding UTF-8 --release 17 -d out library\src\main\java\demo\Greeting.java
java -cp out demo.Greeting
~~~

This verifies the Java source, **not that the Gradle plugin was applied**. Plugin verification must use the Gradle CLI.

### 10.2. Inspecting the task graph and compiler logs

~~~bash
./gradlew :library:test --dry-run --console=plain
./gradlew :library:compileJava --info --console=plain
./gradlew :library:tasks --all --console=plain
~~~

`--dry-run` does not run task actions or execute assertions; it only displays the graph. `--info` helps inspect toolchain/compiler selection and why tasks ran or were up-to-date; do not assume a single exact log line appears in every Gradle version.

## 11. Step-by-step internal plugin application flow

~~~text
Root settings.gradle.kts
   pluginManagement.includeBuild("build-logic")
                   |
                   v
Included build: build-logic
   kotlin-dsl
   precompiled script source
                   |
                   v
Compiled plugin class + descriptor/classpath
                   |
                   v
:library/build.gradle.kts
   plugins { id("acme.java-library-conventions") }
                   |
                   v
java-library + Java17/UTF-8 + Test policies
                   |
                   v
:library:compileJava, :library:test, :library:jar
~~~

Steps:

1. Gradle reads Settings and identifies the plugin-providing included build.
2. When a project script requests the ID, Gradle builds/resolves the plugin's implementation classpath from `build-logic`.
3. The plugin is applied during the **configuration** phase, creating Java source sets and configuring tasks.
4. Gradle finalizes the task graph and executes tasks in the **execution phase**.
5. Task results may be reused via up-to-date checks, build cache, or configuration cache depending on inputs.

**Do not misunderstand:** The build logic plugin classpath **does not automatically become** the Java application's `runtimeClasspath`. If a plugin uses an external dependency to run against the Gradle API, that dependency belongs to the plugin build environment; the Java app only gets the dependencies declared for its module.

## 12. Included build vs composite dependency substitution

Composite builds also support **dependency substitution**, allowing Gradle to replace a repository module dependency with a project inside an appropriate included build. For example, when co-developing a Java library and an application consuming it, you can use `includeBuild("some-library")` to avoid publishing test builds.

That is a different use case from this article:

- **Plugin build:** supplies IDs via `pluginManagement.includeBuild` and runs on the build-script classpath.
- **Library included build:** can replace `implementation("org:module:version")` with a local project for building/testing the application.

Do not accidentally rely on library dependency substitution to prove an internal convention plugin was resolved; the two mechanisms use different classpaths and serve different purposes.

## 13. When should you use `buildSrc` instead of `build-logic`?

`buildSrc` is auto-detected by Gradle and built before main build scripts. It suits a small codebase or a transitional phase. The downside is a broader classpath, and changes to `buildSrc` can invalidate many project configurations.

An explicit `build-logic` included build:

- Has its own Settings and repositories.
- Can be built/tested independently.
- Provides a clear ownership boundary.
- Can host multiple convention/binary plugins.
- Lets each module apply only the plugins it needs.

**No blanket promise** that an included build is always faster: performance depends on Gradle version, dependency graph, compilation/caching, file changes, and how plugins are configured. Changing a shared plugin can still force all modules using it to reconfigure.

### 13.1. Avoid cross-project configuration

Anti-pattern example:

~~~kotlin
subprojects {
    apply(plugin = "java-library")
    tasks.withType<JavaCompile>().configureEach {
        options.encoding = "UTF-8"
    }
}
~~~

This causes modules to be configured externally, can interfere with configuration-on-demand/Isolated Projects, and makes it hard to tell which modules truly need Java Library.

Replace with module-applied plugins:

~~~kotlin
plugins {
    id("acme.java-library-conventions")
}
~~~

Each module declares its own policies, making build scripts easier to review.

## 14. Layering convention plugins

In a large repository, you can split into:

~~~text
acme.java-base-conventions
acme.java-library-conventions
acme.java-application-conventions
acme.java-testing-conventions
acme.java-quality-conventions
acme.publish-library-conventions
~~~

These names are **structural examples**, not already present in the lab except for `acme.java-library-conventions`.

- Base: toolchain, encoding, compiler flags.
- Library: Java Library plugin, API/implementation policy.
- Application: Application plugin, `mainClass`/run/distribution.
- Testing: JUnit/IntegrationTest suites.
- Quality: Checkstyle/PMD/JaCoCo/SpotBugs policy.
- Publishing: `MavenPublication`, POM/licenses, signing/repository rules.

A module can apply multiple plugins **whose ownership does not conflict**. For example, a quality plugin should not arbitrarily change the base plugin's Java toolchain; a publishing plugin should not be applied to every non-published module.

### 14.1. Each policy has one owner

If plugin A sets Java 17 and plugin B sets Java 21, the result may depend on configuration order. Define which plugin controls the Java version, whether it can be overridden, and what happens when both plugins are applied together.

In custom extensions, `Property<T>.convention(default)` usually fits providing an overridable default; `.set(value)` sets the configured value directly. Do not rely on `afterEvaluate` to patch overrides when Providers and typed plugin APIs can handle them.

## 15. External plugins in precompiled script plugins

For core plugins like `java-library`, no separate plugin version/dependency declaration is required. However, when a convention plugin applies an external plugin (for example, Kotlin JVM or a formatting plugin), you must **add the external plugin's implementation artifact to `build-logic` dependencies**.

A precompiled script plugin follows this pattern:

~~~kotlin
plugins {
    id("com.example.external-plugin")
}
~~~

This is **illustrative syntax**, not a verified external plugin ID. To work, the plugin implementation must actually be on the included plugin build's classpath and the plugin ID must be exact.

**Do not use** inside a precompiled script file:

~~~kotlin
plugins {
    id("com.example.external-plugin") version "1.2.3"
}
~~~

Gradle documentation states that `version "..."` and `apply false` syntax are **not supported** inside precompiled script plugins. Versions are managed in the plugin build's dependencies, not in the script applying the plugin. Without the implementation dependency, you may get "plugin not found" even if root `pluginManagement.repositories` includes the plugin portal.

### 15.1. Three independent repository contexts

| Context | Used for |
| --- | --- |
| Root `pluginManagement.repositories` | Finding plugin IDs/markers in the root build |
| `build-logic` `pluginManagement` + `repositories` | Plugin development tooling and dependencies to compile plugins |
| Module `library.repositories` | JUnit and Java application dependencies |

An included build **does not automatically inherit** root repositories/version catalogs. If the environment enables `repositoriesMode.FAIL_ON_PROJECT_REPOS`, declare dependency repositories where policy permits; do not blindly copy module repositories from the lab when prohibited.

## 16. Version Catalog between root and `build-logic`

The root may have:

~~~text
gradle/libs.versions.toml
~~~

to centralize JUnit/plugin/library versions. However, `build-logic` has its own Settings, so it **does not automatically** see the root's `libs`.

If catalog reuse is needed, add to `build-logic/settings.gradle.kts`:

~~~kotlin
dependencyResolutionManagement {
    versionCatalogs {
        create("libs") {
            from(files("../gradle/libs.versions.toml"))
        }
    }
}
~~~

This is an **extension snippet**, only valid when the root catalog file actually exists. Do not paste it into the minimal lab unless `gradle/libs.versions.toml` has been created.

Catalogs manage aliases/version declarations; they do **not** publish plugins or replace `includeBuild`. In precompiled script plugins, be careful with plugin aliases in `plugins {}` because plugin versions/classpaths must be resolved via the plugin build's compilation mechanism. Check the docs for your Gradle Wrapper version, and prefer declaring external plugin implementation dependencies in `build-logic`.

## 17. Java binary plugin mechanism: advanced option

Precompiled script plugins fit Gradle DSL configuration well. When you need custom tasks with `@Input`/`@OutputFile`, `Property<T>` extensions, complex Gradle APIs, or publishing to multiple repositories, a binary plugin implementing `Plugin<Project>` is often easier to test and reuse.

**Option B below is an alternative example**; do not mix it directly with the precompiled plugin setup from sections 4–10 inside the same `build-logic`. Use a separate copy of the repo to practice binary plugins.

### 17.1. Binary plugin directory

~~~text
build-logic/
├── settings.gradle.kts
├── build.gradle.kts
└── src/
    ├── main/java/dev/acme/buildlogic/
    │   ├── JavaPolicyPlugin.java
    │   └── PrintPolicyTask.java
    └── test/java/dev/acme/buildlogic/
        └── JavaPolicyPluginFunctionalTest.java
~~~

Root Settings still uses `pluginManagement.includeBuild("build-logic")`, and the included Settings has its own plugin repositories.

### 17.2. `build-logic/build.gradle.kts` for the binary plugin

~~~kotlin
plugins {
    `java-gradle-plugin`
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

gradlePlugin {
    plugins {
        create("javaPolicy") {
            id = "acme.java-policy"
            implementationClass =
                "dev.acme.buildlogic.JavaPolicyPlugin"
        }
    }
}

dependencies {
    testImplementation(platform("org.junit:junit-bom:5.10.2"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.test {
    useJUnitPlatform()
}
~~~

`java-gradle-plugin` is the Java Gradle Plugin Development plugin. `gradlePlugin` registers the ID and implementation class so Gradle generates plugin descriptors. It also supports Gradle TestKit's plugin-under-test classpath. There is no need to manually create plugin marker metadata for an included build.

### 17.3. `JavaPolicyPlugin.java`

**build-logic/src/main/java/dev/acme/buildlogic/JavaPolicyPlugin.java**

~~~java
package dev.acme.buildlogic;

import org.gradle.api.Plugin;
import org.gradle.api.Project;
import org.gradle.api.plugins.JavaPluginExtension;
import org.gradle.api.tasks.compile.JavaCompile;
import org.gradle.jvm.toolchain.JavaLanguageVersion;

public final class JavaPolicyPlugin implements Plugin<Project> {
    @Override
    public void apply(Project project) {
        project.getPluginManager().apply("java-library");

        JavaPluginExtension java =
                project.getExtensions()
                        .getByType(JavaPluginExtension.class);

        java.getToolchain()
                .getLanguageVersion()
                .set(JavaLanguageVersion.of(17));

        project.getTasks()
                .withType(JavaCompile.class)
                .configureEach(task -> {
                    task.getOptions().setEncoding("UTF-8");
                    task.getOptions().getRelease().set(17);
                });

        project.getTasks().register(
                "printJavaPolicy",
                PrintPolicyTask.class,
                task -> {
                    task.setGroup("help");
                    task.setDescription(
                        "Prints the Java build conventions."
                    );
                }
        );
    }
}
~~~

This is valid Java 17 when compiled in a Gradle plugin project with the Gradle API classpath. `Plugin<Project>.apply(Project)` runs during the configuration phase, while the `PrintPolicyTask` action runs during the execution phase. **Do not** put `System.out.println` inside `apply` and treat it as a task having executed.

### 17.4. `PrintPolicyTask.java`

**build-logic/src/main/java/dev/acme/buildlogic/PrintPolicyTask.java**

~~~java
package dev.acme.buildlogic;

import org.gradle.api.DefaultTask;
import org.gradle.api.tasks.TaskAction;

public abstract class PrintPolicyTask extends DefaultTask {
    @TaskAction
    public void printPolicy() {
        getLogger().lifecycle("Policy: Java 17 / UTF-8");
    }
}
~~~

This task type only logs a fixed message, does not read the live `Project`/Gradle model during execution, and is not annotated `@CacheableTask` because it produces no output. For custom tasks that generate real files, add appropriate property annotations, Providers, and output declarations.

### 17.5. Module applying the binary plugin

In Option B, `library/build.gradle.kts` updates its `plugins` block:

~~~kotlin
plugins {
    id("acme.java-policy")
}
~~~

You can keep the repositories/JUnit dependencies and Java sources from Example A if desired. Run from root:

~~~bash
./gradlew :library:printJavaPolicy --console=plain
~~~

Exact task message:

~~~text
Policy: Java 17 / UTF-8
~~~

Gradle may also print task headers/status; do not treat this single line as the entire stdout.

## 18. Functional testing with Gradle TestKit

Gradle TestKit executes a real Gradle build fixture in a temporary directory. This is a good way to verify that the plugin **resolves by ID and task actions work**, unlike unit tests that mock `Project`.

### 18.1. `JavaPolicyPluginFunctionalTest.java`

**build-logic/src/test/java/dev/acme/buildlogic/JavaPolicyPluginFunctionalTest.java**

~~~java
package dev.acme.buildlogic;

import java.nio.file.Files;
import java.nio.file.Path;
import org.gradle.testkit.runner.BuildResult;
import org.gradle.testkit.runner.GradleRunner;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import static org.junit.jupiter.api.Assertions.assertTrue;

class JavaPolicyPluginFunctionalTest {
    @TempDir
    Path testProjectDir;

    @Test
    void internalPluginCanBeApplied() throws Exception {
        Files.writeString(
            testProjectDir.resolve("settings.gradle.kts"),
            "rootProject.name = \"fixture\"\n"
        );

        Files.writeString(
            testProjectDir.resolve("build.gradle.kts"),
            "plugins { id(\"acme.java-policy\") }\n"
        );

        BuildResult result = GradleRunner.create()
                .withProjectDir(testProjectDir.toFile())
                .withArguments("printJavaPolicy", "--stacktrace")
                .withPluginClasspath()
                .build();

        assertTrue(
            result.getOutput().contains(
                "Policy: Java 17 / UTF-8"
            )
        );
    }
}
~~~

`withPluginClasspath()` uses the plugin-under-test classpath prepared by `java-gradle-plugin` for TestKit; the fixture applies the ID in `plugins {}` and executes for real. TestKit is available per plugin-development conventions; the test framework JUnit must still be declared as in the build-logic file above.

Run:

~~~bash
./gradlew -p build-logic test validatePlugins --console=plain
~~~

`test` runs the JUnit functional test. `validatePlugins` can catch task/plugin metadata issues when building the plugin; it does not replace functional testing. The expected result is a passing test and the fixture task producing the asserted log line. Gradle task logs vary by version/OS.

### 18.2. Why is TestKit better than only testing `apply`?

TestKit can catch:

- Unresolvable plugin ID/descriptor.
- Wrong package in `implementationClass`.
- Unregistered task or wrong task name.
- Configuration exception when Gradle applies the plugin.
- Gradle/Java compatibility issues.
- Runtime issues when task actions run.
- Configuration Cache problems if the test fixture also passes `--configuration-cache`.

For binary plugins distributed across teams, you can use `GradleRunner.withGradleVersion(...)` to test Gradle versions in your support matrix. Never assume a single pass on Gradle 9.x means Gradle 8.x or 10.x is supported.

## 19. Custom extensions and managed properties

A binary plugin with multiple configuration values needs an **extension**. Example Java file (an advanced snippet, not part of the minimal binary plugin):

~~~java
package dev.acme.buildlogic;

import org.gradle.api.provider.Property;

public abstract class BuildPolicyExtension {
    public abstract Property<Integer> getJavaRelease();
}
~~~

In `JavaPolicyPlugin.apply`, you can add:

~~~java
BuildPolicyExtension extension =
        project.getExtensions().create(
            "buildPolicy",
            BuildPolicyExtension.class
        );

extension.getJavaRelease().convention(17);
~~~

Then a module can configure:

~~~kotlin
buildPolicy {
    javaRelease.set(21)
}
~~~

**These are illustrative snippets**; for the actual Java compile target to change according to the extension value, you must also wire the `Provider` to the toolchain/`JavaCompile` properties and test module overrides. Do not assume that merely creating the `javaRelease` extension makes `options.release` update automatically. When overridable defaults are desired, `convention(17)` is better than hard-coding or calling `set` in multiple places.

## 20. Configuration Cache and build logic

**Configuration Cache** saves the task graph/configured state to skip re-running the configuration phase if inputs do not change. **Build Cache** saves task outputs by inputs/cache key. **Dependency Cache** saves downloaded artifacts/metadata. They are distinct.

Changing plugin code in `build-logic` can cause Gradle to recompile the plugin, invalidate the configuration cache of projects applying that plugin, and force tasks to rerun if configuration/compiler options changed. An included build does not eliminate this cost completely.

### 20.1. Testing configuration cache

Option A:

~~~bash
./gradlew :library:test --configuration-cache --console=plain
./gradlew :library:test --configuration-cache --console=plain
~~~

In supported environments, the second run can reuse the cache entry. Cache hits are not guaranteed every time (inputs, environment, Gradle version, and task requests may differ). On failure, read the configuration-cache report and fix the task/plugin design.

### 20.2. Anti-patterns

- Using `Project`/`Gradle`/`Settings` objects inside a task action.
- Capturing live extensions, arbitrary closures, or unmodeled environment state as inputs.
- Using `afterEvaluate` to run logic that could use Providers/plugin APIs.
- Eagerly resolving configurations during plugin `apply` unnecessarily.
- Writing files/network at configuration time without tracking inputs.
- Using `tasks.create(...)` for many tasks when `register` works.
- Deeply nested cross-project `subprojects` configuration.
- Reading secrets in a task action and printing them to logs.
- Allowing multiple convention plugins to overwrite the same property without an owner.

Prefer `tasks.register`, `tasks.named`, `configureEach`, `Provider<T>`, `Property<T>`, and `@Input`, `@OutputFile`, `@InputFiles` annotations for custom tasks. Avoid using Gradle internal APIs if the plugin is expected to work across multiple Gradle versions.

## 21. IDE sync and troubleshooting

When adding/changing `build-logic` source, the IDE may not yet have synced plugin descriptors or type-safe accessors:

1. Check that root Settings registered the included build properly.
2. Check `build-logic/settings.gradle.kts` and its separate plugin repositories.
3. Run the Gradle CLI to separate IDE issues from real Gradle errors.
4. If the CLI passes while the IDE fails, reload the Gradle project / sync the Wrapper and Gradle JVM.
5. If the CLI fails, run with `--stacktrace` to distinguish plugin source compilation errors from plugin resolution errors.

Suggested commands:

~~~bash
./gradlew -p build-logic build --stacktrace --console=plain
./gradlew :library:help --stacktrace --console=plain
./gradlew :library:test --info --console=plain
~~~

`:library:help` can verify plugin application/configuration before compiling Java. If a plugin ID is not found, check `pluginManagement.includeBuild` and filename/ID before editing Java code.

### 21.1. Typical errors

| Symptom | Cause | How to fix |
| --- | --- | --- |
| `Plugin [id: 'acme.java-library-conventions'] was not found` | `pluginManagement.includeBuild` missing/wrong path | Fix root Settings, check plugin ID from filename |
| `Could not resolve kotlin-dsl` | Plugin repositories in included build missing/blocked | Check `build-logic` Settings and mirrors |
| `Unresolved reference: java` | `java-library` not applied in precompiled `plugins` block or accessor missing | Apply plugin at the right time, use typed API |
| `Unresolved reference: testImplementation` | Java/Test configurations do not exist yet | Apply Java plugin first, check script scope |
| External plugin not found | Plugin implementation JAR missing from `build-logic` dependency classpath | Add proper artifact and version to `build-logic` |
| Root has a repository, yet `build-logic` cannot resolve | Included build does not inherit repositories | Configure `build-logic` repositories separately |
| `libs` does not exist in `build-logic` | Root Version Catalog does not automatically carry into included build | Explicitly import catalog in `build-logic` Settings |
| `Plugin ... already on classpath with unknown version` | Mixing version/marker with plugin already on classpath | Choose one owner for plugin versions |
| JDK 17 toolchain not found | JDK not installed or resolver not configured | Provision Java 17 on the machine/CI |
| Test task runs without JUnit engine | Missing JUnit dependencies/launcher | Declare `testImplementation`/`testRuntimeOnly` |
| Source compiles with Java 11 instead of 17 | Convention plugin not applied or config overridden | Check toolchain, compile task options |
| `:build-logic` is not a subproject | It is an included build, not `include(":...")` | Run `-p build-logic` |
| TestKit fixture cannot find plugin | Wrong `gradlePlugin` ID or missing `withPluginClasspath` | Fix `implementationClass`/descriptor/TestKit |
| `validatePlugins` reports errors | Invalid typed task annotations/metadata | Fix task type and input/output declarations |
| Configuration Cache fails due to `Project` reference | Task action holds live `Project`/extension | Use managed properties/Providers |
| Plugin code changed, yet IDE still reports old error | IDE sync/cache/Gradle JVM | Run Gradle CLI and reload project |
| Plugin classpath depends on incompatible version | Gradle/JDK/API version mismatch | Pin plugin versions and test compatibility |
| Plugin policy applied to every module | Unintended `subprojects`/root mutation | Switch to explicit plugin application |
| CI build logic fails while local passes | Wrapper, credentials, repositories, JDK differ | Compare `build-logic` config independently of root |
| Binary plugin published, but consumer cannot find marker | Missing plugin marker publication | Use plugin development + proper publishing |
| Task runs with no console output | Logger level or task up-to-date/skipped | Check task outcome and logging config |

### 21.2. Diagnostic workflow

1. Read whether the error is **plugin resolution**, **script compilation**, **configuration**, or **task execution**.
2. Check the `build-logic` path in root Settings; do not inspect the wrong folder.
3. Confirm the plugin ID matches the filename or `gradlePlugin.plugins.id`.
4. Build the plugin project separately first: `./gradlew -p build-logic build`.
5. Check repositories of the right build and plugin classpath dependencies.
6. Run `./gradlew :library:help` to see if the module configures cleanly.
7. Next, run `:library:test` to verify Java/tests.
8. For binary plugins, run TestKit and `validatePlugins`.
9. For cache issues, run `--configuration-cache` and read the problems report.
10. When local/CI differ, compare Wrapper/JDK/Gradle JVM/credentials/mirrors.

Do not fix errors by disabling quality gates, copying plugin JARs of unknown origin, or forcing `subprojects` to apply another plugin copy without knowing its source.

## 22. Publishing a binary plugin for multiple repositories

If a plugin needs to be used across **multiple source repositories outside the same monorepo**, you can publish the binary plugin to a controlled Maven artifact repository or the Gradle Plugin Portal.

With Option B already registered:

~~~kotlin
gradlePlugin {
    plugins {
        create("javaPolicy") {
            id = "acme.java-policy"
            implementationClass =
                "dev.acme.buildlogic.JavaPolicyPlugin"
        }
    }
}
~~~

you can integrate the `maven-publish` plugin so Gradle creates plugin publication metadata (the implementation artifact and the plugin marker) per the Java Gradle Plugin Development plugin mechanism.

External consumers can use:

~~~kotlin
plugins {
    id("acme.java-policy") version "1.0.0"
}
~~~

This is the **syntax when the plugin is published and repository/marker are configured**, unlike a local included build which needs no version.

### 22.1. What is a plugin marker?

Modern Gradle `plugins { id(...) version(...) }` needs to map a **plugin ID/version** to an implementation module. Plugin marker artifacts perform that mapping. Simply uploading an implementation JAR does not guarantee the `plugins` DSL can locate the ID without a marker or explicit plugin resolution strategy.

### 22.2. CI/release policy for binary plugins

- Pin plugin version and Gradle/JDK compatibility.
- Run unit/functional tests with TestKit across supported versions.
- Keep published versions immutable.
- Never hard-code repository credentials.
- Verify both plugin marker and implementation artifacts exist in the staging repository.
- Use an **independent** consumer project to verify `plugins { id(...) version(...) }` from the exact repository.
- Do not mix build plugin dependencies with production application dependencies.
- Perform license/security reviews of Gradle plugin artifacts and transitive dependencies.

If a plugin only serves one monorepo and evolves alongside the application, an included build is usually simpler than publishing on every change.

## 23. CI: verify `build-logic` before modules

Option A:

~~~bash
set -e
./gradlew -p build-logic build --console=plain
./gradlew :library:clean :library:test --console=plain
./gradlew :library:jar --console=plain
~~~

Option B:

~~~bash
set -e
./gradlew -p build-logic test validatePlugins --console=plain
./gradlew :library:printJavaPolicy --console=plain
~~~

**Do not run both command sets against the same `build-logic` config without switching plugin IDs.** They are two independent implementations for learning purposes.

Inspect the task graph:

~~~bash
./gradlew :library:test --dry-run --console=plain
~~~

This command only shows which tasks are selected; it does not execute JUnit tests. When CI requires confidence in build logic, actually run the tests instead of using `--dry-run` as evidence.

### 23.1. Testing matrix

An internal plugin might only support the single Gradle Wrapper version in the repo. If published to multiple repos, test officially supported Gradle/JDK versions rather than assuming a Gradle 9 plugin runs on Gradle 8 or Gradle 10.

### 23.2. Security

Gradle plugins execute code inside builds/CI, so govern plugin repositories, artifact verification, and credentials. Never put access tokens in source or logs. When a plugin needs a secret to access a repository, pass it via Gradle Providers/secret stores per policy and avoid retaining secrets in task state unnecessarily.

## 24. Exercises and answers

**Question 1.** Why is `pluginManagement { includeBuild("build-logic") }` needed in root Settings?

**Answer:** So plugin IDs produced by the included build participate in plugin resolution for the modern `plugins {}` DSL.

**Question 2.** Does `include(":build-logic")` replace `includeBuild("build-logic")`?

**Answer:** No. One is a subproject, while the other is an independent included Gradle build.

**Question 3.** What plugin ID does `acme.java-library-conventions.gradle.kts` produce?

**Answer:** `acme.java-library-conventions` when there is no package declaration.

**Question 4.** What does a precompiled Kotlin DSL script plugin need in `build-logic`'s build file?

**Answer:** ``plugins { `kotlin-dsl` }`` and appropriate repositories/dependencies.

**Question 5.** Is `useJUnitPlatform()` alone enough to run JUnit Jupiter tests?

**Answer:** No. JUnit Jupiter dependencies, test engine, and launcher are needed on test runtime.

**Question 6.** Should the Java Library plugin be applied again in the module?

**Answer:** No need, because the convention plugin already applies `java-library`.

**Question 7.** Do plugin build repositories automatically inherit root repositories?

**Answer:** No. An included build has its own Settings/dependencies.

**Question 8.** Does the root `libs` Version Catalog automatically appear in `build-logic`?

**Answer:** No, it must be imported/declared if used.

**Question 9.** Why not specify `version "..."` inside the `plugins` block of a precompiled script plugin?

**Answer:** `version`/`apply false` syntax is not supported there; external plugin implementation versions must be resolved via `build-logic` dependencies.

**Question 10.** Does the type-safe `java {}` accessor appear if `java-library` is only applied with `apply(plugin=...)` in the script body?

**Answer:** Not guaranteed the way it is when the plugin is in the `plugins` block; use typed APIs when needed.

**Question 11.** What is `GradleRunner.withPluginClasspath()` for?

**Answer:** Gives the TestKit fixture the implementation classpath of the plugin under test so it can apply the plugin ID.

**Question 12.** Why shouldn't a custom task hold `Project` inside its task action?

**Answer:** It violates Configuration Cache/isolated task state rules; model inputs/outputs via Providers instead.

**Question 13.** When should you write a binary plugin in Java?

**Answer:** When you need typed tasks, extensions/managed properties, complex logic, or want to publish the plugin across multiple repos.

**Question 14.** How does `buildSrc` differ from included `build-logic`?

**Answer:** `buildSrc` is auto-detected by Gradle; `build-logic` must be declared with `includeBuild` and can be tested/organized independently.

**Question 15.** What does `java -cp library/build/classes/java/main demo.Greeting` print?

**Answer:** One line `Xin chào, Lan!` per the Java source in the article.

**Question 16.** Is uploading only the binary plugin JAR enough for consumer `plugins { id("acme.java-policy") version "1.0.0" }`?

**Answer:** Not always enough; plugin marker metadata or an equivalent plugin resolution strategy is needed.

**Question 17.** Does `--dry-run` prove tests passed?

**Answer:** No, it does not execute task actions.

**Question 18.** Does changing convention plugin code guarantee a Configuration Cache hit?

**Answer:** No; changed code/configuration inputs can invalidate the cache.

## 25. Practical application checklist

1. Create `build-logic` as a separate Gradle build.
2. Put `pluginManagement.includeBuild("build-logic")` in root Settings.
3. Use `kotlin-dsl` for precompiled script plugins.
4. Use `java-gradle-plugin`/`Plugin<Project>` for binary plugins.
5. Pick stable plugin IDs that do not collide with Gradle core.
6. Split conventions into Java base/library/application/testing/quality/publishing.
7. Let modules apply plugins themselves in `plugins {}`.
8. Set Java toolchain/encoding/release explicitly and verify with Gradle.
9. Declare test dependencies separately or in the right testing convention plugin.
10. Use lazy configuration APIs and managed properties.
11. Distinguish root plugin repos, included build deps repos, and app repos.
12. Import the version catalog into the included build if needed.
13. Do not mix plugin classpath with app runtime classpath.
14. Test plugins independently; use Gradle TestKit for functional tests.
15. Check `--configuration-cache` and the Gradle/JDK version matrix.
16. Avoid `subprojects` cross-project policies and unnecessary `afterEvaluate`.
17. Manage external plugin versions/capabilities per policy.
18. When publishing a binary plugin, publish both marker metadata and implementation.
19. Never store secrets in source/logs.
20. Maintain CI quality gates for both plugins and module consumers.

**Summary:**

~~~text
Root settings.gradle.kts
   pluginManagement.includeBuild("build-logic")
             |
             v
build-logic (independent build)
   kotlin-dsl -> precompiled .gradle.kts plugin
      or
   java-gradle-plugin -> binary Plugin<Project>
             |
             v
:library plugins { id("acme.java-library-conventions") }
             |
             v
Java Library plugin + Java 17 policy + JUnit Platform
             |
             v
compileJava / test / jar

include(":build-logic") != includeBuild("build-logic")
Plugin classpath != application runtimeClasspath
buildSrc auto-detected != build-logic explicitly included
~~~

## 26. Official documentation

1. Gradle — Sharing Build Logic between Subprojects: https://docs.gradle.org/current/userguide/sharing_build_logic_between_subprojects.html
2. Gradle — Composite Builds (Included Builds): https://docs.gradle.org/current/userguide/composite_builds.html
3. Gradle — Precompiled Script Plugins: https://docs.gradle.org/current/userguide/implementing_gradle_plugins_precompiled.html
4. Gradle — Advanced Precompiled Script Plugins: https://docs.gradle.org/current/userguide/pre_compiled_script_plugin_advanced.html
5. Gradle — Introduction to Plugins: https://docs.gradle.org/current/userguide/plugins.html
6. Gradle — Implementation Options for Plugins: https://docs.gradle.org/current/userguide/implementing_gradle_plugins.html
7. Gradle — Binary Plugins: https://docs.gradle.org/current/userguide/writing_plugins.html
8. Gradle — Gradle TestKit: https://docs.gradle.org/current/userguide/test_kit.html
9. Gradle — Testing Plugins: https://docs.gradle.org/current/userguide/testing_gradle_plugins.html
10. Gradle — Kotlin DSL Primer/Type-safe Accessors: https://docs.gradle.org/current/userguide/kotlin_dsl.html
11. Gradle — Configuration Cache: https://docs.gradle.org/current/userguide/configuration_cache.html
12. Gradle — Configuration Cache Requirements: https://docs.gradle.org/current/userguide/configuration_cache_requirements.html
13. Gradle — Java Toolchains: https://docs.gradle.org/current/userguide/toolchains.html
14. Gradle — Writing Custom Tasks: https://docs.gradle.org/current/userguide/implementing_custom_tasks.html
15. Gradle — Publishing Gradle Plugins: https://docs.gradle.org/current/userguide/publishing_gradle_plugins.html

**Version and scope:** `/current/` links point to current documentation and may not match your project's Gradle Wrapper. When applying in practice, check JDK requirements, plugin APIs, and version compatibility against your Wrapper. The precompiled plugin sample and binary plugin sample are **two independent approaches**, not two scripts to paste on top of each other inside the same `build-logic/build.gradle.kts`.