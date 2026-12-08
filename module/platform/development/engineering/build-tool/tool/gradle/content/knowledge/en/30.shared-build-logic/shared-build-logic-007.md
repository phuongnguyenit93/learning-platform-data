# Managing Build Logic Dependencies Separately from Application Dependencies in Gradle

## 1. Both say `dependencies`, yet they are not the same classpath

A Java project using Gradle involves at least **two worlds of source code** during a build:

1. **Build logic**: code that tells Gradle which plugins to apply, which tasks to create/configure, how to check the project, and how to organize the build workflow. It runs while **Gradle executes the build**, typically on the Gradle JVM and plugin/build-script classloaders.
2. **Application/library code**: code in `src/main/java` or `src/main/kotlin` that the project produces. It is compiled into classes/JARs, executed on the application's JVM, or consumed by external libraries.

Both worlds can declare Java libraries, yet **why and where they need those libraries are completely different**.

For example:

- A convention plugin uses **Guava** to normalize task labels during the build. Guava must be present when **the plugin is run by Gradle**, not because the Java application needs Guava.
- The application uses **Apache Commons Lang** inside `Main.main`. Commons Lang must be on the **application's compile/runtime classpath**, not a mandatory dependency for compiling the convention plugin.
- JUnit Jupiter serves **the application's unit tests**; it does not automatically become an application runtime library, nor is it automatically a test dependency of the build-logic project.

Key conclusion:

> **`implementation(...)` applies within the scope of the project and plugin that declared it.** `implementation("com.google.guava:guava:...")` in `build-logic/build.gradle.kts` does not automatically add Guava to `app:runtimeClasspath`. For the application to use Guava, the corresponding dependency must be declared on `app` or explicitly added to the `app` project by a plugin.

This is a core principle when building **shared build logic**: keep build tools separate from business libraries to avoid classpath bloat, version conflicts, and the risk of shipping build tools inside released products.

## 2. Diagram of independent classpaths and repositories

```text
                      Gradle invocation
                              |
        +---------------------+---------------------+
        |                                           |
        v                                           v
  BUILD LOGIC WORLD                         APPLICATION WORLD
        |                                           |
        +-- settings.gradle.kts                     +-- app/build.gradle.kts
        |     pluginManagement                      |     plugins { ... }
        |                                           |
        +-- included build: build-logic              +-- src/main/java
        |     build.gradle.kts                       |
        |       plugins { java-gradle-plugin }       +-- implementation(commons-lang3)
        |       implementation(Guava)                |
        |                                           +-- src/test/java
        +-- JavaConventionsPlugin.java               |     testImplementation(JUnit)
        |     ConventionInfoTask.java                |
        |       imports Guava CaseFormat             +-- compileClasspath/runtimeClasspath
        |                                           |     commons-lang3
        v                                           v
  Gradle plugin classpath                       Application classpath
  Guava supports plugin/task                    Commons Lang supports Main
        |                                           |
        +------ plugin can CONFIGURE app -----------+
               yet plugin dependency does NOT
               automatically become app dependency
```

You can picture a plugin as **a tool in the factory**, and application dependencies as **components in the product**. Hammers, rulers, and test rigs support manufacturing; they are not automatically packaged into the product when it leaves the factory.

This is a **conceptual model**, not a claim that Gradle only has exactly two Java classloaders. In reality there are also the Gradle runtime, settings scripts, build scripts, plugin classloaders, included builds, annotation processors, and toolchains. What must be preserved is **the scope of dependency resolution and classpath for each purpose**.

### 2.1. Quick distinction table

| Where configured | Whom the dependency serves | Automatically on app runtime classpath? |
| --- | --- | --- |
| `build-logic/build.gradle.kts` → `implementation` | Custom plugin/task code in build logic | **No** |
| `buildSrc/build.gradle.kts` → `implementation` | Build logic code in `buildSrc` | **No** |
| `buildscript { dependencies { classpath(...) } }` | Legacy build script/plugin classpath | **No** |
| `plugins { id("...") version "..." }` | Gradle plugin applied to project | **No**, unless the plugin explicitly adds an app dependency |
| `pluginManagement.repositories` | Locating plugin markers/implementations for the plugin DSL | Not an app runtime repository |
| `app/dependencies { implementation(...) }` | Main application code at compile and runtime | **Yes**, on the app's runtime classpath |
| `app/dependencies { runtimeOnly(...) }` | Code needed only at runtime | **Yes**, on the runtime classpath |
| `app/dependencies { testImplementation(...) }` | Compiling/running tests in the test source set | Not automatically in main runtime classpath |
| `app/dependencies { compileOnly(...) }` | Compilation, without entering main runtime from that declaration | No |
| `annotationProcessor(...)` | Processor running when `JavaCompile` compiles | Not app runtime by default |
| `gradlePluginPortal()` | Repository for finding plugin artifacts | Not automatically an application repository |

**A library can appear in multiple scopes if declared in multiple places.** When Guava is both a plugin tool dependency and an app implementation dependency, the two declarations can use different versions depending on Gradle/plugin compatibility and their separate graphs. Never rely on Guava downloaded by Gradle/a plugin to compile the app.

## 3. Build logic mechanisms and their dependency scopes

Gradle supports several ways of organizing build logic code. Know where they run so dependencies go in the right place.

### 3.1. Direct build script

A project can write logic directly inside `build.gradle.kts`:

```kotlin
plugins {
    java
}

tasks.register("printInfo") {
    doLast {
        println("Build logic in this build script")
    }
}
```

The script is evaluated by Gradle to configure tasks; it does not become an application Java class. When scripts get complex or shared across modules, extract them into structured, independently tested plugins/convention plugins.

### 3.2. `buildSrc`

`buildSrc` is a special directory detected by Gradle at the build root. Gradle compiles sources there and places its classes/build logic onto the classpath of the main build's build scripts.

Example:

```text
root/
├── settings.gradle.kts
├── build.gradle.kts
├── buildSrc/
│   ├── build.gradle.kts
│   └── src/main/java/dev/learning/BuildHelper.java
└── app/
    ├── build.gradle.kts
    └── src/main/java/...
```

If `buildSrc` needs a library to compile the helper:

```kotlin
// buildSrc/build.gradle.kts
plugins {
    `java-gradle-plugin`
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("com.google.guava:guava:33.3.0-jre")
}
```

Guava here is a dependency of **the `buildSrc` project**. The fact that `BuildHelper.java` can use `CaseFormat` does not allow `app/src/main/java` to import Guava automatically.

`buildSrc` is convenient initially, yet Gradle often must compile and watch `buildSrc` changes before configuring the main build. In large projects, `buildSrc` can make many build scripts/configurations share a broad build-logic scope. Therefore, a dedicated **included build `build-logic`** is often better suited for large-scale shared logic. This is an organizational recommendation, not that `buildSrc` is forbidden.

### 3.3. Included build `build-logic`

A `build-logic` directory with independent `settings.gradle.kts`, `build.gradle.kts`, and sources can act as an **included build**. It has its own dependency repositories, configurations, and plugin tasks.

Example in root settings:

```kotlin
pluginManagement {
    includeBuild("build-logic")
}

rootProject.name = "dependency-boundaries-lab"
include("app")
```

When `build-logic` builds Gradle plugins, `pluginManagement.includeBuild(...)` lets plugin resolution in the main build find plugins from local source **early enough to apply in `plugins { ... }`**.

In some setups, `includeBuild("build-logic")` outside `pluginManagement` can also participate in composite builds and plugin resolution accordingly. However, this article uses the `pluginManagement` form for **plugin-producing builds** to make intent explicit. Do not confuse it with `include(":build-logic")`: the latter registers a subproject rather than creating a separate included build.

### 3.4. Plugins published on the Plugin Portal / Maven repositories

When a plugin is published for reuse across projects:

```kotlin
plugins {
    id("some.public.plugin") version "1.2.3"
}
```

Gradle must resolve the plugin ID, version, marker, and implementation from appropriate plugin repositories. Those JARs serve **Gradle build logic**; they do not automatically turn into app dependencies.

In this article, that ID/version is **illustrative syntax**, not a claim that a real plugin named `some.public.plugin` exists. The runnable example uses local plugin `dev.learning.java-conventions` built by the build itself.

## 4. Distinguishing repositories for plugins, build logic, and applications

Both might say `mavenCentral()` or `gradlePluginPortal()`, yet **where it is declared** determines its scope.

### 4.1. `pluginManagement.repositories`

In the main build's `settings.gradle.kts`:

```kotlin
pluginManagement {
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}
```

This list primarily resolves **plugin requests** from `plugins { ... }` and plugin resolution for that build. If a plugin only exists in an internal repository, configure the appropriate plugin repository here or through Gradle-supported plugin resolution mechanisms.

**Do not** infer that the application can download `org.apache.commons:commons-lang3` simply because the main build has `pluginManagement.repositories.mavenCentral()`.

### 4.2. `app.repositories` or `dependencyResolutionManagement.repositories`

In `app/build.gradle.kts`:

```kotlin
repositories {
    mavenCentral()
}
```

This is where project `:app` resolves `implementation`, `testImplementation`, `runtimeOnly`, etc. If an organization centralizes repositories in settings:

```kotlin
dependencyResolutionManagement {
    repositories {
        mavenCentral()
    }
}
```

then you must obey the build's repository mode. Under `RepositoriesMode.FAIL_ON_PROJECT_REPOS`, do not add `repositories` blocks inside individual projects. The runnable example in this article declares it **in the app project** to make the boundary visible.

### 4.3. `build-logic.repositories`

The included build `build-logic` is a separate Gradle build, so it must have a source to fetch **plugin implementation dependencies**:

```kotlin
// build-logic/build.gradle.kts
repositories {
    mavenCentral()
}

dependencies {
    implementation("com.google.guava:guava:33.3.0-jre")
}
```

Having `app.repositories.mavenCentral()` in the main build does not let `build-logic` borrow that repository automatically. If build logic needs a private Maven repository, configure it **inside `build-logic` or its settings**, not mistakenly inside `:app`.

### 4.4. `buildscript.repositories` and the legacy classpath

Legacy plugins/build logic may write:

```kotlin
buildscript {
    repositories {
        mavenCentral()
    }
    dependencies {
        classpath("org.apache.commons:commons-lang3:3.14.0")
    }
}
```

This is the **build script classpath**, not `app:implementation`. A library present there can be used by build scripts/plugins in the appropriate classloader context, yet the application's Java source still needs its own dependency to import that class.

`buildscript` is useful when working with certain legacy plugins; for modern plugins, prefer `plugins { ... }`, `pluginManagement`, and convention plugins for clearer plugin resolution and versioning.

### 4.5. Repository and configuration table

| Question | Where to check |
| --- | --- |
| Where are plugin IDs from `plugins` looked up? | `settings.pluginManagement.repositories` or a plugin-producing included build |
| Where are JARs needed to run a custom Gradle plugin fetched? | Repositories of the plugin build project, e.g., `build-logic.repositories` |
| Where does `:app` download Commons Lang from? | `:app.repositories` or `dependencyResolutionManagement.repositories` |
| Where is a legacy plugin classpath downloaded from? | `buildscript.repositories` |
| Where are app test libraries fetched from? | Same project dependency repositories, but `testImplementation`/`testRuntimeOnly` configuration |
| Which repository are plugin artifacts published to? | `publishing.repositories` of the plugin-producing build |
| Which repository are app/library artifacts published to? | `publishing.repositories` of the app/library project |

**A repository is not a classpath.** A repository tells Gradle where to find artifacts; a **configuration/dependency declaration** decides which graph an artifact belongs to. Having `mavenCentral()` without declaring `implementation` will not put Commons Lang onto the app's compile classpath.

## 5. Complete practice lab: Java 17, two independent dependency graphs

We build a project containing:

- An **included build `build-logic`** implementing a **Java 17 binary Gradle plugin**.
- That plugin uses **Guava `CaseFormat`** in a Gradle task `conventionInfo`.
- A **Java 17 app** applying the plugin, while its own source uses only **Apache Commons Lang `StringUtils`**.
- The app has a JUnit 5 unit test, showing test dependencies also have their own scope.
- Commands inspecting `runtimeClasspath` of the app and `build-logic` prove **Guava does not automatically appear in the app's graph**.

### 5.1. Directory layout

```text
dependency-boundaries-lab/
├── settings.gradle.kts
├── build-logic/
│   ├── settings.gradle.kts
│   ├── build.gradle.kts
│   └── src/main/java/dev/learning/
│       ├── JavaConventionsPlugin.java
│       └── ConventionInfoTask.java
└── app/
    ├── build.gradle.kts
    └── src/
        ├── main/java/demo/Main.java
        └── test/java/demo/MainTest.java
```

No need to pre-create `build/`. Gradle generates outputs during compile/run. In a brand-new project without a Gradle Wrapper, a compatible installed Gradle version is needed to generate the Wrapper once.

**Environment:** Modern Gradle supporting Java 17 (e.g., Gradle 8.5+), JDK 17 recognized by Gradle, Maven Central or an appropriate dependency cache. The example needs no Android SDK, Kotlin application plugin, Docker, or repository credentials.

### 5.2. Root `settings.gradle.kts`

```kotlin
pluginManagement {
    includeBuild("build-logic")
}

rootProject.name = "dependency-boundaries-lab"
include("app")
```

Analysis:

- `includeBuild("build-logic")` registers the local plugin-producing build.
- `include("app")` registers the **application subproject** in the main build.
- `build-logic` has its own `settings`; it is not a `:build-logic` subproject of root.
- The root project name is `dependency-boundaries-lab`; it does not affect Commons Lang/Guava coordinates.
- No extra plugin repository beyond defaults is needed since the Gradle plugins used in the lab are built-in or local to the included build.

### 5.3. `build-logic/settings.gradle.kts`

```kotlin
rootProject.name = "build-logic"
```

An independent build should have a distinct identity. When a real project has multiple included builds, avoid duplicate build names so Gradle can clearly distinguish project/task paths.

### 5.4. `build-logic/build.gradle.kts`

```kotlin
plugins {
    `java-gradle-plugin`
}

repositories {
    mavenCentral()
}

java {
    toolchain.languageVersion.set(JavaLanguageVersion.of(17))
}

dependencies {
    // Serves only compilation/runtime of the custom Gradle plugin.
    implementation("com.google.guava:guava:33.3.0-jre")
}

gradlePlugin {
    plugins {
        create("javaConventions") {
            id = "dev.learning.java-conventions"
            implementationClass = "dev.learning.JavaConventionsPlugin"
        }
    }
}
```

The `java-gradle-plugin` (Gradle Plugin Development plugin) registers plugin IDs/implementation classes, provides the Gradle API for plugin compilation as designed, and generates plugin descriptors.

**Guava sits inside `dependencies` of the `build-logic` project**, not inside `app`. It is downloaded so `ConventionInfoTask` can import `com.google.common.base.CaseFormat`. The plugin implementation and its required dependencies must be loadable by Gradle when the plugin/task runs.

Do not add `implementation("com.google.guava:guava:...")` in `app` just to "make the plugin work": that adds Guava unnecessarily to the application graph without fixing the root cause if `build-logic` lacks classpath dependencies.

### 5.5. Java code registering the plugin

**File `build-logic/src/main/java/dev/learning/JavaConventionsPlugin.java`:**

```java
package dev.learning;

import org.gradle.api.Plugin;
import org.gradle.api.Project;

public final class JavaConventionsPlugin implements Plugin<Project> {
    @Override
    public void apply(Project project) {
        project.getPluginManager().apply("java");

        project.getTasks().register(
                "conventionInfo",
                ConventionInfoTask.class
        );
    }
}
```

This class implements `Plugin<Project>`, invoked by Gradle when a project applies ID `dev.learning.java-conventions`.

- `apply("java")` ensures the app project has the Java plugin.
- `register("conventionInfo", ...)` creates a task for the app.
- The plugin **does not add Guava to `app.dependencies`**.
- The `ConventionInfoTask` task type is supplied by build logic, not an application class.

In a real project, a convention plugin might configure toolchains, compiler flags, test frameworks, or quality checks, though not every customization should be applied unconditionally. The lab intentionally keeps the plugin small and easy to inspect to focus on dependency isolation.

### 5.6. Custom task actually calling Guava

**File `build-logic/src/main/java/dev/learning/ConventionInfoTask.java`:**

```java
package dev.learning;

import com.google.common.base.CaseFormat;
import org.gradle.api.DefaultTask;
import org.gradle.api.tasks.TaskAction;

public abstract class ConventionInfoTask extends DefaultTask {
    @TaskAction
    public void printConventionInfo() {
        String label = CaseFormat.LOWER_HYPHEN.to(
                CaseFormat.UPPER_CAMEL,
                "build-logic"
        );

        getLogger().lifecycle("Build logic helper: " + label);
    }
}
```

`CaseFormat.LOWER_HYPHEN.to(CaseFormat.UPPER_CAMEL, "build-logic")` returns **`BuildLogic`**. This is where the Guava dependency **is actually used** by a Gradle task implementation.

This task only logs a diagnostic line, produces no output files, and is not designed to be cacheable. Gradle will execute the task whenever requested; this behavior fits an illustrative task. For production tasks that transform files, declare `@Input`/`@OutputFile` or Gradle Property APIs and ensure configuration cache compatibility.

### 5.7. `app/build.gradle.kts`

```kotlin
plugins {
    application
    id("dev.learning.java-conventions")
}

java {
    toolchain.languageVersion.set(JavaLanguageVersion.of(17))
}

repositories {
    mavenCentral()
}

dependencies {
    // Only the app needs Commons Lang to run Main.main.
    implementation("org.apache.commons:commons-lang3:3.14.0")

    // Test dependencies belong to the app's test classpath.
    testImplementation("org.junit.jupiter:junit-jupiter:5.10.2")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher:1.10.2")
}

application {
    mainClass.set("demo.Main")
}

tasks.test {
    useJUnitPlatform()
}
```

Notice:

- `application` is a built-in Gradle plugin providing the `run` task.
- `id("dev.learning.java-conventions")` locates the plugin from included `build-logic`; no need to publish the plugin to the Portal.
- Both the custom plugin's `apply("java")` and the Application plugin request the Java plugin; Gradle applies the Java plugin idempotently without creating two conflicting Java plugins just because it was requested twice.
- `repositories.mavenCentral()` in `app` serves Commons Lang and JUnit for `app`; it **does not replace** `repositories` in `build-logic`.
- `implementation(commons-lang3)` places Commons Lang on the main compile/runtime classpaths.
- `testImplementation(JUnit)` does not automatically add JUnit to `app:runtimeClasspath` for main sources.
- There is no `implementation(Guava)` in `app`: the app does not need Guava to compile or run its main Java code.

### 5.8. Application code

**File `app/src/main/java/demo/Main.java`:**

```java
package demo;

import org.apache.commons.lang3.StringUtils;

public final class Main {
    private Main() {
    }

    public static String greeting(String name) {
        return "Hello, " + StringUtils.capitalize(name) + "!";
    }

    public static void main(String[] args) {
        String name = args.length == 0 ? "gradle" : args[0];
        System.out.println(greeting(name));
    }
}
```

`Main` imports `StringUtils` from Commons Lang because **the application needs** this library. It does not import Guava `CaseFormat`; that class belongs to the build-logic plugin code.

**File `app/src/test/java/demo/MainTest.java`:**

```java
package demo;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

final class MainTest {
    @Test
    void createsGreeting() {
        assertEquals("Hello, Gradle!", Main.greeting("gradle"));
    }
}
```

The test uses JUnit Jupiter from `app:testImplementation`. The build-logic plugin does not need the app's JUnit Jupiter to compile plugin code.

### 5.9. Generating the Gradle Wrapper and running

If the repo already has a Gradle Wrapper, keep the existing Wrapper. If building from scratch, you need a compatible Gradle installation to run once:

```bash
gradle wrapper
```

Then, from **`dependency-boundaries-lab`**:

Linux/macOS:

```bash
./gradlew --version
./gradlew :app:conventionInfo --console=plain
./gradlew :app:run --quiet
./gradlew :app:test --console=plain
```

Windows PowerShell:

```powershell
.\gradlew.bat --version
.\gradlew.bat :app:conventionInfo --console=plain
.\gradlew.bat :app:run --quiet
.\gradlew.bat :app:test --console=plain
```

When `build-logic`, the Java toolchain, and dependencies are properly set up:

**Line logged by custom Gradle task `conventionInfo` at lifecycle level:**

```text
Build logic helper: BuildLogic
```

**Stdout produced by application `Main.main` when running `:app:run --quiet`:**

```text
Hello, Gradle!
```

Gradle may print extra task and build status lines for `conventionInfo` since `--console=plain` is used, yet the custom task's string is exact as above. `:app:test` should complete with zero assertion failures.

**These commands do not claim the app contains Guava.** They demonstrate the plugin runs with Guava on the build-logic classpath while the application uses its own Commons Lang.

## 6. Proving the two dependency graphs do not mix

### 6.1. Inspecting app compile/runtime classpaths

From the root project:

```bash
./gradlew :app:dependencies --configuration compileClasspath
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew :app:dependencies --configuration testRuntimeClasspath
```

For the lab:

- `app`'s `compileClasspath` contains `org.apache.commons:commons-lang3:3.14.0`.
- `app`'s `runtimeClasspath` also contains Commons Lang because of `implementation`.
- `testRuntimeClasspath` contains dependencies required for app tests, including JUnit/JUnit Platform as configured.
- **Guava was not requested by `app` via `implementation`, so it is not an app dependency merely because the plugin uses it.**

If another plugin or another dependency of `app` actively pulls Guava in, the real graph will differ. The accurate statement is: **plugin dependencies are not automatically copied into the app runtime graph**; not "Guava can never appear in any build."

### 6.2. Inspecting `build-logic`'s own `runtimeClasspath`

Use the root Wrapper to run a task against the independent `build-logic` directory:

```bash
./gradlew -p build-logic dependencies --configuration runtimeClasspath
```

Windows PowerShell:

```powershell
.\gradlew.bat -p build-logic dependencies --configuration runtimeClasspath
```

`build-logic` output includes `com.google.guava:guava:33.3.0-jre` along with its transitive dependencies. `build-logic` does not automatically gain `org.apache.commons:commons-lang3:3.14.0` just because `app` declared Commons Lang.

To address included-build tasks from root, you can check the composite build identity and use the corresponding path per your Gradle version; `-p build-logic` above is explicit about which project directory we are inspecting.

### 6.3. Comparing with `dependencyInsight`

In `app`:

```bash
./gradlew :app:dependencyInsight \
    --dependency commons-lang3 \
    --configuration runtimeClasspath
```

One-line command if your shell does not support backslashes:

```bash
./gradlew :app:dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath
```

In `build-logic`:

```bash
./gradlew -p build-logic dependencyInsight --dependency guava --configuration runtimeClasspath
```

`dependencyInsight` shows why a module/version was selected within **the queried configuration**. Never run `:app:dependencyInsight --dependency guava` and conclude Guava "does not exist anywhere" when the command only inspects `app`'s graph.

### 6.4. Trying to import Guava into application source

On a **copy** of the project, add the following import and call to the app code:

```java
// Illustrative snippet placed in app, not a standalone Java file:
import com.google.common.base.CaseFormat;
```

```java
// Method/expression snippet used in app:
String label = CaseFormat.LOWER_HYPHEN.to(
        CaseFormat.UPPER_CAMEL,
        "app-source"
);
```

If `app` has not declared Guava and no other dependency brings Guava onto its compile classpath, `:app:compileJava` **cannot resolve `com.google.common.base.CaseFormat`**. Build logic using Guava cannot rescue the app's compiler error.

**The right fix depends on intent:**

- If this is genuinely an application feature: add `implementation("com.google.guava:guava:33.3.0-jre")` in **`app/build.gradle.kts`**, reviewing API/license/security/runtime impact.
- If it is only needed to normalize Gradle task labels: keep the Guava code in **`build-logic`** and remove the import from `app`.
- If a plugin wants to impose a common dependency on `app`: the plugin must **explicitly configure the app dependency** (see section 7), rather than expecting classpaths to leak across boundaries.

After the experiment, restore the original `Main.java` so the project runs as in section 5.

## 7. Why can a plugin with its own dependencies still add app dependencies?

Distinguish two operations:

1. **Plugin uses a library to execute itself**: `build-logic.dependencies.implementation(Guava)` enables the Gradle plugin task to use `CaseFormat`.
2. **Plugin configures dependencies for the project it is applied to**: `project.getDependencies().add("implementation", "...")` gives **the application project** a new dependency.

Both happen inside the plugin, yet they are two distinct behaviors.

### 7.1. Example of a plugin intentionally adding a dependency to the app

Java snippet to put inside `apply(Project project)` of a custom plugin **if organizational policy wants this**:

```java
project.getPluginManager().apply("java");

project.getDependencies().add(
        "implementation",
        "com.google.guava:guava:33.3.0-jre"
);
```

When the app applies the plugin, Guava becomes a dependency in `app:implementation`, resolved through `app`'s repositories. **That is an explicit configuration decision, not an automatic side effect of Guava being in `build-logic`.**

Do not add this snippet to the lab project; doing so would invalidate the `app has no Guava` experiment in section 6.

### 7.2. Rules for adding dependencies via convention plugins

A convention plugin may **intentionally** add dependencies to standardize:

- JUnit test runtime / `testImplementation` when mandated by the team.
- A shared logging API or annotation processor.
- Code quality check plugins with their own tool dependencies.
- A dependency platform/BOM per policy.
- A library used by generated code when genuinely required.

Avoid hiding too many important dependencies where developers cannot see them. Convention plugins should have clear names, documented policies, graph diagnostics, and tests ensuring configuration does not accidentally inject unwanted runtime dependencies.

### 7.3. Do not call `project.dependencies.add` before the configuration exists

In plugin code, a configuration like `implementation` is typically created once the Java plugin has been applied. If a plugin adds a dependency before applying the Java plugin, it may fail with a missing configuration error.

Thus the illustrative sequence:

```java
project.getPluginManager().apply("java");
project.getDependencies().add(
        "implementation",
        "org.apache.commons:commons-lang3:3.14.0"
);
```

makes sense when a custom plugin truly wants to standardize Commons Lang across apps. However, this also mutates the app dependency graph; only do it when required, never to patch a missing dependency of the `build-logic` plugin itself.

## 8. How do `plugins` DSL, `buildscript`, and plugin dependencies differ?

### 8.1. `plugins { id(...) }`: requesting a plugin by ID

Example:

```kotlin
plugins {
    id("dev.learning.java-conventions")
}
```

When the plugin resides in an included build registered in `pluginManagement.includeBuild`, Gradle finds the implementation from local `build-logic`, compiles the plugin, and loads its code.

If using a plugin from a repository:

```kotlin
plugins {
    id("org.example.analysis") version "1.2.3"
}
```

this is **illustrative syntax**; `org.example.analysis` is not claimed to exist. The version helps locate the plugin marker and implementation artifact. Plugin repositories are configured in the relevant build's `pluginManagement`.

### 8.2. `buildscript { classpath(...) }`: the build script's classpath

Legacy example:

```kotlin
buildscript {
    repositories {
        mavenCentral()
    }
    dependencies {
        classpath("org.apache.commons:commons-lang3:3.14.0")
    }
}
```

It does not automatically place Commons Lang onto `:app:compileClasspath`. This adds to the classpath for **running the build script or legacy plugin code**, not declaring dependencies for the Java application output.

If Gradle script code uses a plugin from `buildscript.classpath`, it can be applied via the legacy `apply(plugin = "...")` mechanism when plugin ID and descriptor match. With modern plugins, the `plugins` DSL is usually easier for managing versions and repositories.

### 8.3. `build-logic implementation`: dependency to build/execute the plugin

When `build-logic` has:

```kotlin
dependencies {
    implementation("com.google.guava:guava:33.3.0-jre")
}
```

it creates a dependency in **the `build-logic` project**. That differs from `buildscript.classpath` because Guava is compiled/packaged within **the Gradle plugin implementation dependency graph** of an independent build. The end result is still that Guava serves plugin code, **not an app runtime dependency**.

### 8.4. `app implementation`: product dependency

```kotlin
dependencies {
    implementation("org.apache.commons:commons-lang3:3.14.0")
}
```

The goal is compiling/running the app with Commons Lang. When the Application plugin builds a distribution, Commons Lang can be placed inside the app's runtime `lib` directory; Guava, used solely by the convention plugin, has no reason to appear there automatically.

### 8.5. Same name `implementation`, different configuration

In each project, the `java` or `java-library` plugin creates configurations serving **that project's** Java sources. `build-logic` is a separate Java project, and `app` is a separate Java project.

Therefore, the right question is not just "was `implementation` declared?", but:

- `implementation` **in which project?**
- Which plugin created the configuration?
- Which task consumes the configuration?
- Which artifacts enter runtime/compile classpaths?
- Which repository resolves that configuration?

## 9. Plugin marker and implementation artifacts

An external Gradle plugin typically has two coordinate layers:

1. **Plugin ID/version** requested in the `plugins` DSL.
2. **Implementation artifact** containing plugin code and the dependencies the plugin needs to run.

Gradle Plugin Portal / marker artifacts map a plugin request to its implementation. When a plugin is registered in an included build via `java-gradle-plugin`, Gradle resolves it from **the source build** instead of needing to publish a plugin marker to a repository.

Do not assume adding:

```kotlin
repositories {
    mavenCentral()
}
```

to `app/build.gradle.kts` will fix:

```text
Plugin [id: 'org.example.plugin'] was not found
```

Plugin resolution requires configuring `pluginManagement.repositories` or an included plugin build, whereas app project repositories serve the application's dependency configurations.

### 9.1. Plugin transitive dependencies and version conflicts

A plugin implementation may depend on Guava, ASM, Kotlin, Groovy, or various other libraries. Those libraries can live on plugin classloaders, yet should never be relied upon as classpath for Java app sources.

If two plugins require incompatible versions of the same library, classloader or API linkage conflicts can arise in build logic. Debugging steps:

- Inspect plugin IDs/versions and the Gradle Wrapper version.
- Inspect `build-logic:dependencies` or legacy `buildEnvironment` in the right scope.
- Check the Java runtime running Gradle, plugin compatibility, and classloaders.
- Do not "fix" it by randomly editing `app:implementation`; that normally does not alter the Gradle plugin classpath.

### 9.2. A build logic dependency is not necessarily on the app's JAR classpath

Even if Guava was downloaded into `~/.gradle/caches` for the plugin, the cache file only proves Gradle has the artifact on disk. It **does not prove the artifact is part of `:app:runtimeClasspath`**.

The cache stores artifacts for many configurations/projects. To inspect a graph, always use `dependencies --configuration ...` or `dependencyInsight` on the exact project/configuration.

## 10. Precompiled script convention plugin: an alternative

Instead of writing a Java binary plugin, Gradle can compile a `.gradle.kts` convention script plugin inside an included build.

Example of an **independent alternative**:

```text
build-logic/
├── settings.gradle.kts
├── build.gradle.kts
└── src/main/kotlin/
    └── dev.learning.java-conventions.gradle.kts
```

**File `build-logic/build.gradle.kts` in this option:**

```kotlin
plugins {
    `kotlin-dsl`
}

repositories {
    gradlePluginPortal()
}
```

**File `build-logic/src/main/kotlin/dev.learning.java-conventions.gradle.kts`:**

```kotlin
plugins {
    `java-library`
}

java {
    toolchain.languageVersion.set(JavaLanguageVersion.of(17))
}
```

This is **an alternative to `java-gradle-plugin` + Java classes** from the lab, not files to mix into the main example. With precompiled script plugins, the plugin ID is usually inferred from the script filename (minus `.gradle.kts`); the implementation is compiled inside `build-logic`.

If the convention script needs to apply an **external Gradle plugin** inside:

- The external plugin's implementation artifact may need to be declared in `build-logic.dependencies` so the script compiler/plugin implementation has it.
- Inside a precompiled script plugin, normally apply the plugin ID **without a version** in the convention script's `plugins` block because the version is managed via `build-logic` dependencies.
- `build-logic`'s plugin portal serves resolution required to compile the build logic plugins.
- Do not put external plugin implementation dependencies inside `app:implementation` to fix a "plugin ID not found" error.

A real external plugin example depends on **real implementation artifact coordinates and version**, which do not always match the plugin ID. Check the plugin's documentation and verify Gradle version compatibility before declaring.

### 10.1. Why not use `subprojects { ... }` to enforce every rule?

A root script could write:

```kotlin
subprojects {
    plugins.apply("java")
}
```

but that is **cross-project configuration**, making it hard to tell where a project gets its policies, creating configuration-time coupling, and hindering Gradle optimizations.

Convention plugins usually help:

- Each project explicitly declares the plugin policies it applies.
- Build logic has its own sources/tests/dependencies.
- Changes are reviewed like source code.
- Dependencies serving plugins stay separate from the app's graph.
- Reusable across builds via published plugins or `includeBuild`.

A very small project does not need a complex plugin setup, but as shared logic grows, this approach pays off.

## 11. Version catalogs in build logic and in the app

The main build's version catalog usually resides at:

```text
gradle/libs.versions.toml
```

and is exposed as the `libs` accessor in projects of the main build when configured by default. **Included build `build-logic` is a separate build**, so it **does not automatically inherit the main build's version catalog** just from `includeBuild("build-logic")`.

### 11.1. Two catalogs do not unify automatically

Suppose the main build has:

```toml
[versions]
commons = "3.14.0"

[libraries]
commons-lang3 = { module = "org.apache.commons:commons-lang3", version.ref = "commons" }
```

The app can write:

```kotlin
dependencies {
    implementation(libs.commons.lang3)
}
```

yet `build-logic` does not automatically get the same `libs` accessor unless it configures its own version catalog or imports the catalog appropriately.

### 11.2. Sharing a catalog via import when genuinely needed

One option in **`build-logic/settings.gradle.kts`** when the main repo has `gradle/libs.versions.toml`:

```kotlin
dependencyResolutionManagement {
    versionCatalogs {
        create("libs") {
            from(files("../gradle/libs.versions.toml"))
        }
    }
}

rootProject.name = "build-logic"
```

This is an **alternative** to the short settings file in the lab. It requires the catalog file to exist and the relative path to be valid. Do not paste it into the lab unless the project has a corresponding TOML file.

Even when sharing **version definitions**, the dependency configurations remain separate: `build-logic.dependencies.implementation(libs.guava)` and `app.dependencies.implementation(libs.guava)` are two declarations in **two different projects**. A shared alias does not merge their graphs into one shared classpath.

### 11.3. Plugin aliases and plugin version management

In the main build, plugin versions can be managed via `pluginManagement` or a version catalog. An included build using external plugins may require separate versions depending on Gradle/Kotlin DSL/plugin compatibility.

Do not assume main `libs.plugins.*` is available in `build-logic`, and do not remove versions everywhere just for the sake of a single central file. The goal is **a clear version policy** while keeping dependency boundaries intact.

## 12. Toolchains for the Java app vs the JVM running Gradle plugins

Three Java-related versions may be involved:

| Java context | What is running? | How to inspect/configure |
| --- | --- | --- |
| Gradle runtime JVM | Gradle daemon and plugin code | `./gradlew --version`, IDE Gradle JVM |
| Java toolchain for `build-logic` | Compiler building custom plugin classes | `build-logic/java.toolchain` |
| Java toolchain for `app` | Compiler building the Java application | `app/java.toolchain` |

The lab picks the Java 17 toolchain for both `build-logic` and `app` for simplicity. However, **the toolchain does not copy plugin libraries onto the application's runtime classpath**.

A plugin compiled to Java 21 bytecode may fail to run on a Java 17 Gradle daemon, even if the app validly targets Java 17. Conversely, the app may target Java 11 while the plugin needs a Java 17 Gradle runtime if Gradle/plugin versions require it. These are two separate compatibility contracts.

### 12.1. `options.release` does not change dependency scopes

If `app` uses:

```kotlin
tasks.withType<JavaCompile>().configureEach {
    options.release.set(11)
}
```

then `JavaCompile` constrains the source/bytecode/Java SE API baseline to 11 for that task. It **does not change** `build-logic.dependencies.implementation(Guava)` or move Guava into the app graph. JDK compatibility and dependency classpaths are two independent configuration axes.

### 12.2. Plugin code must fit the JVM running Gradle

If a `build-logic` custom plugin is loaded by Gradle, the JVM running Gradle must be able to load the bytecode and APIs used by the plugin. The Gradle toolchain compiling the plugin must still be chosen to fit plugin execution requirements.

Do not set `options.release.set(8)` across all build logic just because the app targets Java 8, unless you intentionally need a Gradle plugin supporting JVM 8 on a compatible Gradle version (modern Gradle releases enforce their own minimum runtime JVM). Choose the plugin's target for Gradle runtime compatibility, and the app's target for the product.

## 13. Testing dependencies of build logic vs testing dependencies of the app

The application has:

```kotlin
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.10.2")
}
```

If you want to write unit tests for the plugin inside `build-logic`, you must declare test dependencies **in `build-logic/build.gradle.kts`**.

Supplementary snippet example:

```kotlin
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.10.2")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher:1.10.2")
    testImplementation(gradleTestKit())
}

tasks.test {
    useJUnitPlatform()
}
```

`gradleTestKit()` provides Gradle TestKit support for plugin testing. These snippets are **optional for `build-logic`**, not required to run the `conventionInfo` lab. The fact that `app` already has JUnit Jupiter does not make `build-logic` test sources compile automatically.

### 13.1. Why use TestKit for convention plugins?

Plugin code can register/configure tasks wrongly, add unintended dependencies, or fail on another Gradle version. Unit tests for helper logic are helpful, yet many bugs only surface when Gradle executes a real build.

Gradle TestKit can run a temporary fixture project to:

- Apply the plugin by ID.
- Invoke a task created by the plugin.
- Assert expected task outcomes and logs.
- Verify the plugin does not inject unwanted dependencies into `runtimeClasspath`.
- Test the plugin across Gradle/JDK versions supported by the organization.

**Never** run TestKit in a way that connects automatically to production repositories and overwrites artifacts. Use safe fixtures/repositories, pin dependencies, and control network access.

### 13.2. Do not confuse plugin test runtime with application test runtime

`build-logic:testRuntimeClasspath` may contain Gradle TestKit, JUnit, or Guava. `app:testRuntimeClasspath` may contain Commons Lang and JUnit. They are **two separate graphs**, even when sharing some artifacts at the same version.

A plugin test failure should not be "fixed" by adding an implementation dependency to `app`. Read the exact task and project path shown in the error stacktrace.

## 14. Annotation processors, code generation, and tool dependencies

Build logic is not limited to Gradle plugins. Several tools run during a build:

- Annotation processors executed by `javac` while compiling sources.
- Code generators creating Java/Kotlin sources or resources.
- Checkstyle/PMD/SpotBugs tools running inside verification tasks.
- Javadoc/doclets, formatting tools, or API compatibility scanners.
- Kotlin compiler plugins or bytecode transformers.

Depending on the plugin, these tools use **dedicated configurations**, not necessarily `app:implementation` or `build-logic:implementation`.

### 14.1. Annotation processor example

In a Java application project:

```kotlin
dependencies {
    annotationProcessor("org.example:codegen-processor:1.2.3")
}
```

These are **illustrative coordinates**, not a claim of a real artifact. By intent, the processor serves the compile task with its own classpath; it **does not automatically become an app runtime dependency**.

If generated source calls a specific runtime library, the app still needs to declare the matching dependency. The tool generating source and the library called by generated code are **two separate needs**.

### 14.2. Scanner tool dependencies

The Checkstyle plugin has its own configuration for the Checkstyle tool and extensions; code quality tool JARs have no business sitting in `app:runtimeClasspath`. If merely applying Checkstyle puts Checkstyle dependencies into the app JAR, check packaging settings or misplaced app dependencies.

Likewise, a vulnerability scanner using an HTTP client library inside a plugin does not mean the app must use that client. Never put every build-supporting dependency into a Java app's `implementation`.

## 15. Risks of mixing dependency scopes

### 15.1. Classpath pollution

If you copy all build-logic libraries into `app` `implementation`, the app compile classpath bloats, resolution/analysis slows down, and code may accidentally rely on libraries outside the product's intended API.

For example, `app` does not need Guava, yet adds it because the convention plugin uses it:

```kotlin
dependencies {
    implementation("com.google.guava:guava:33.3.0-jre")
}
```

This actually alters the app's dependency graph. When packaging/distributions copy runtime dependencies, Guava and its transitives end up shipped in the product. Avoid adding "just in case" declarations when app code does not need them.

### 15.2. Version conflicts between build tools and the application

A plugin might need Guava version A in the Gradle JVM while the app needs Guava version B at runtime. When the two graphs stay separate, they can be managed independently, though the plugin classloader can still conflict with **other plugins**.

Forcing both plugin and app onto one version without checking compatibility can break both. Always verify:

- Build-logic tool/version compatibility.
- App API/ABI/runtime compatibility.
- Gradle plugin API/JVM requirements.
- The application's runtime graph.
- Resolved transitive dependency constraints/versions.

### 15.3. Increasing the artifact's attack surface

When an unneeded build-tool package enters app runtime, the artifact grows larger, adds libraries requiring vulnerability updates, and expands CVE surface area. Conversely, build-logic dependencies are also sensitive because plugin code runs with build-process/CI privileges.

**Separating classpaths does not mean ignoring build dependency security.** Both must be governed, using policies matched to each group's privileges and runtime environment.

### 15.4. Do not draw conclusions from `~/.gradle/caches`

You may see `guava-33.3.0-jre.jar` in the Gradle dependency cache after a build. That does not mean it belongs in the app JAR. The artifact cache stores files for many projects/configurations.

Inspect **the graph of the right project and configuration**. `./gradlew :app:dependencies --configuration runtimeClasspath` is far more reliable than searching for Guava filenames on disk.

## 16. Per-build dependency locking and verification

The included build `build-logic` is a separate build with its own dependency configuration and version policy. The main build can likewise use separate dependency locking/verification for the app.

### 16.1. Explicit versions, avoiding dynamic versions

For plugin/tool dependencies:

```kotlin
dependencies {
    implementation("com.google.guava:guava:33.3.0-jre")
}
```

Specific versions make changes easier to review and bugs easier to reproduce. Avoid carelessly writing:

```kotlin
// NOT RECOMMENDED for reproducible build logic:
dependencies {
    implementation("com.google.guava:guava:+")
}
```

Dynamic versions can cause CI today to pick a different plugin dependency than yesterday and alter build behavior even when app dependencies did not change.

### 16.2. A shared version catalog does not replace separate lock states

Using one `libs.versions.toml` for both `app` and `build-logic` helps **align version requests**, yet does not unify dependency graphs, build caches, or lockfiles. Gradle dependency locking must be applied/maintained within the relevant build/configurations.

If `build-logic` and `app` resolve transitive dependencies under different constraints, results can still differ. That is not necessarily wrong since the two projects have different purposes.

### 16.3. Dependency verification and supply chain

Plugin dependencies execute within the build process and may read sources/credentials or write outputs; therefore pay special attention to:

1. Using plugins only from trusted sources with explicit versions.
2. Checking checksums/signatures/dependency verification when policy requires.
3. Scoping repositories and filtering groups/credentials properly.
4. Avoiding uncontrolled "arbitrary URL" plugin repositories.
5. Restricting CI token permissions and never logging secrets in plugins.
6. Updating build-logic dependencies for relevant CVEs/bugs.
7. Never equating "the plugin ran successfully" with "the app code was verified."

Build logic in an included build may need its own dependency verification setup; do not assume every main-build policy automatically reapplies in an independent build.

## 17. Configuration cache and impact when changing build logic

One advantage of convention plugins is that logic has a clearer source and structure than duplicating blocks in root `subprojects`.

However, when editing `build-logic`:

- Plugin classes or behavior may change.
- Gradle may need to recompile `build-logic`.
- Projects using the plugin may need to be reconfigured/re-evaluated when relevant inputs change.
- Configuration cache and build cache only help if tasks/plugins are compatible and declare state/inputs properly.
- Classpath changes can invalidate caches for dependent plugins.

Do not conclude "moving into `build-logic` definitely makes every build faster" without measuring. The main value is **clear scope, reuse, maintainability, testability, and isolation**.

### 17.1. Avoid keeping `Project` references in task actions

In production plugins/tasks, never write anonymous task actions capturing `Project` references to arbitrarily read the Gradle model during execution. That can break configuration cache compatibility.

The lab uses a **typed task class** `ConventionInfoTask` with `@TaskAction`; there is no need to capture `Project` in a closure. For tasks processing real files, pass data via Gradle `Property`/`Provider` and declare inputs/outputs.

### 17.2. Logging does not replace tests

`conventionInfo` shows Guava was loaded and called inside the plugin, yet a diagnostic log **is not a comprehensive unit test**. For plugins required in CI/production, add proper plugin validation and integration tests.

## 18. Questions on external Gradle plugin dependencies

### 18.1. What if a convention plugin wants to apply an external plugin?

You may need to add the **external plugin's implementation artifact** to `build-logic.dependencies` and apply the plugin ID inside the convention plugin. That is a dependency for **build logic**, not `app` `implementation`.

A public plugin may have:

- A plugin ID different from its artifact coordinates.
- A plugin marker pointing to a separate implementation module.
- Transitive dependencies requiring specific JDK/Gradle versions.
- Separate repositories for plugin markers or implementations.

Therefore, read the documentation for that exact plugin/version rather than assuming:

```text
plugin id = artifactId = Gradle module name
```

always holds. That **is not guaranteed**.

### 18.2. When is a plugin version placed at the root?

Plugin versions can be managed via `pluginManagement.plugins`, version catalogs, or convention plugin dependency models depending on how the plugin is applied. When an external plugin is applied inside a precompiled convention plugin, version management normally lives in `build-logic` dependencies instead of adding `version` to the precompiled script plugin's request.

The key is knowing **who actually resolves the plugin**: the main build's `plugins` DSL, legacy `buildscript`, or the `build-logic` project. Each uses different repositories and dependency configurations.

### 18.3. What if a plugin requires a newer Java version than the application?

Plugin code runs on the Gradle JVM. App code runs on the app runtime. In principle, a Java 17 plugin can build a library targeting Java 11 if the Gradle runtime/JDK/compiler support that setup. There is no need to ship plugin dependencies alongside the library to satisfy that requirement.

## 19. Troubleshooting and fixing at the right layer

| Error/symptom | Common cause | Where to fix |
| --- | --- | --- |
| `Package com.google.common.base does not exist` in `ConventionInfoTask` | `build-logic` lacks Guava compile dependency | `build-logic/dependencies`, `build-logic` repositories |
| `NoClassDefFoundError: com/google/common/base/CaseFormat` running plugin task | Plugin runtime classpath lacks Guava or classloader conflict | `build-logic` runtime dependency/plugin packaging |
| `Package org.apache.commons.lang3 does not exist` in `app/Main.java` | `app` lacks Commons Lang compile dependency | `app/dependencies`, `app` repositories |
| `app` cannot import Guava even though plugin uses it | Two scopes properly isolated as designed | Only add Guava to `app` if `app` truly needs it |
| `Plugin [id: 'dev.learning.java-conventions'] was not found` | `pluginManagement.includeBuild` wrong path or plugin ID/registration wrong | Root settings and `gradlePlugin` |
| `Plugin [id: 'external.plugin'] was not found` | Missing plugin repo/marker/version | `pluginManagement.repositories` or plugin resolution |
| `app` cannot resolve `commons-lang3`, yet plugin downloads Guava | `app` missing project dependency repository or network | `app` repositories/settings `dependencyResolutionManagement` |
| Build logic cannot resolve Guava even though `app` downloads Commons Lang | `build-logic` lacks its own repository | `build-logic.repositories` |
| `Task 'conventionInfo' not found` | Plugin not applied or task registered in another project | `app/plugins`, `JavaConventionsPlugin`, task path |
| `UnsupportedClassVersionError` loading plugin | Gradle runtime JVM too old for plugin bytecode | Gradle JVM / `build-logic` compilation target |
| `UnsupportedClassVersionError` running app | Application runtime too old for app bytecode | App toolchain/release target or runtime |
| Gradle plugin fails with `NoSuchMethodError` | Plugin API/classpath version conflict | Gradle/plugin versions, `build-logic` transitive dependencies |
| App runtime missing Commons Lang | Packaged classpath missing `implementation` dependency | App `runtimeClasspath`/distribution |
| App unexpectedly contains Guava | Plugin explicitly added dependency or app dependency pulls it transitively | `:app:dependencies --configuration runtimeClasspath` |
| `buildSrc` sees Guava, yet app code does not | `buildSrc` classpath is build logic, not app | Expected design; check app `implementation` |
| `libs` accessor missing in included build | Version catalog not imported into independent build | `build-logic/settings.gradle.kts` |
| Gradle plugin tests missing JUnit | App test dependency does not serve `build-logic` tests | `build-logic/testImplementation` |
| Build slow after plugin edit | Rebuild/configuration cache invalidation or plugin tasks | Analyze task graph, Gradle performance tools |
| `repository ... not found` on plugin request | Confused plugin repositories with project repositories | Settings `pluginManagement` vs project repositories |
| Security scan flags CVE in plugin's Guava | Build logic has its own dependencies and sensitive CI privileges | Upgrade/test `build-logic` Guava, review plugin |
| Security scan flags CVE in app's Commons Lang | Application uses library in the product | Upgrade/test app dependency graph |
| CI passes locally, fails remotely | Toolchain, network, plugin repo/credentials differ | Inspect each build's environment and pin versions |
| `dependencies` shows empty at project root | Queried wrong project/configuration | Run `:app:dependencies` or `-p build-logic` |

### 19.1. Layer-by-layer debugging

**Step 1 — locate where the stacktrace happens.** `ConventionInfoTask.java`, `JavaConventionsPlugin.java`, `app/Main.java`, or an external plugin? The location tells you which build to fix.

**Step 2 — inspect Gradle/plugin/JDK:**

```bash
./gradlew --version
./gradlew javaToolchains
./gradlew :app:tasks --all
```

**Step 3 — inspect the exact dependency graphs:**

```bash
./gradlew :app:dependencies --configuration compileClasspath
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew -p build-logic dependencies --configuration runtimeClasspath
```

**Step 4 — inspect why versions were selected:**

```bash
./gradlew :app:dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath
./gradlew -p build-logic dependencyInsight --dependency guava --configuration runtimeClasspath
```

**Step 5 — separate plugin resolution from project dependency resolution.** If a plugin ID is not found, check settings `pluginManagement`/registration. If app Java imports fail, check `app:compileClasspath`.

**Step 6 — rerun a small task in the right scope:**

```bash
./gradlew :app:conventionInfo --stacktrace --console=plain
./gradlew :app:compileJava --stacktrace --console=plain
./gradlew :app:run --console=plain
```

Do not wipe all Gradle caches as your first step. Only if resolution is right yet a task uses stale outputs should you inspect up-to-date inputs, Gradle logs, and cache states.

## 20. Equivalent Groovy DSL configuration

If the project uses Groovy DSL, the boundary mindset remains identical. This is an **alternative** for several Kotlin DSL files, not scripts to run simultaneously.

**Root `settings.gradle`:**

```groovy
pluginManagement {
    includeBuild('build-logic')
}

rootProject.name = 'dependency-boundaries-lab'
include 'app'
```

**`build-logic/build.gradle`:**

```groovy
plugins {
    id 'java-gradle-plugin'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    implementation 'com.google.guava:guava:33.3.0-jre'
}

gradlePlugin {
    plugins {
        javaConventions {
            id = 'dev.learning.java-conventions'
            implementationClass = 'dev.learning.JavaConventionsPlugin'
        }
    }
}
```

**`app/build.gradle`:**

```groovy
plugins {
    id 'application'
    id 'dev.learning.java-conventions'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    implementation 'org.apache.commons:commons-lang3:3.14.0'
    testImplementation 'org.junit.jupiter:junit-jupiter:5.10.2'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.10.2'
}

application {
    mainClass = 'demo.Main'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
```

The Java source/plugin classes from section 5 need no changes when switching DSLs. Each build uses **one** suitable DSL file; never leave both `build.gradle` and `build.gradle.kts` with parallel contents in the same directory expecting Gradle to merge them.

## 21. When may a build-logic dependency legitimately enter the product?

There are cases where build tools generate code or bundle supporting libraries, yet placing a JAR in the product must be an **explainable decision**, not an accidental side effect.

Valid examples:

- A plugin standardizes `testImplementation(JUnit)` for every app with a test suite per policy.
- A plugin applies a BOM/platform to selected Java projects.
- A plugin adds a runtime library because framework-generated code requires it.
- A plugin creates a plugin-specific configuration for tool execution.
- A build pipeline packages a required agent/launcher into the distribution by design.

Unreasonable examples:

- App does not use Guava, yet copies Guava into `app:implementation` just because a plugin uses Guava.
- Adding `gradleApi()` or Gradle runtime libraries into the application JAR.
- Putting Maven repository credentials into `src/main/resources` so a plugin can access them.
- Using `fileTree("~/.gradle/caches")` as the app runtime classpath.
- Trying to import `build-logic` classes in `app/src/main/java` instead of creating a properly published shared library.

If the application genuinely needs **a piece of Java code** currently sitting in build logic, extract it into a **domain-neutral library** with a clear API/contract, and let build logic and the app depend on that library independently. Never depend directly on a Gradle plugin implementation artifact as a business library.

## 22. Practice exercises

**Exercise A — create the lab.** Create the files/directory tree from section 5, run `:app:conventionInfo` and `:app:run --quiet`. Confirm Gradle task line `Build logic helper: BuildLogic` and app stdout `Hello, Gradle!`.

**Exercise B — compare graphs.** Run `:app:dependencies --configuration runtimeClasspath` and `-p build-logic dependencies --configuration runtimeClasspath`. Note which project/configuration owns Commons Lang and Guava.

**Exercise C — intentionally import Guava in `app`.** On a copy, add `CaseFormat` in `app`'s `Main.java` without declaring the dependency. Predict the compiler error. Why didn't `build-logic` having Guava help `app`?

**Exercise D — fix at the right layer.** If `app` actually needed `CaseFormat`, add Guava to `app.dependencies.implementation` and recompile. Then remove the dependency since `app` does not need it, restoring minimal dependency discipline.

**Exercise E — missing Guava in `build-logic`.** Temporarily remove `implementation(Guava)` from `build-logic` and run `:app:conventionInfo`. Does the error happen during plugin compilation or app compilation? Restore the dependency in the right build.

**Exercise F — plugin actively adding an app dependency.** On a plugin copy, call `project.getDependencies().add("implementation", Guava coordinate)` after applying the Java plugin. Observe Guava appearing in `app:runtimeClasspath`. Explain the difference between this operation and a dependency in `build-logic`.

**Exercise G — repositories.** Temporarily remove `mavenCentral()` from `build-logic` in a clean-cache environment. Why don't `app` repositories supply Guava to the included build? Restore the configuration.

**Exercise H — plugin resolution.** Remove `pluginManagement.includeBuild("build-logic")` and try applying the local custom plugin. Where does the plugin ID error get reported? Why isn't adding `mavenCentral()` to `app.repositories` the right fix?

**Exercise I — test classpaths.** Add a Gradle plugin unit test in `build-logic` and configure JUnit/TestKit dependencies separately. Why doesn't `app:testImplementation` compile plugin tests?

**Exercise J — version catalog.** Create a shared catalog and import it into `build-logic/settings.gradle.kts`, using an alias for Guava. Why doesn't sharing the catalog alias merge the two configurations?

**Exercise K — security review.** Suppose the plugin's Guava has a CVE while the app does not use Guava. Classify the impact on the Gradle CI build environment vs app runtime, and propose how to upgrade/test the right build.

**Exercise L — independent plugin testing.** Use Gradle TestKit to apply the convention plugin to a fixture project, verify task `conventionInfo`, and assert the plugin does not add Guava to app runtime.

**Exercise M — switch DSL.** Rewrite root/settings, `build-logic`, and `app` in Groovy DSL per section 20 while keeping the Java sources. Re-run output verification commands.

**Exercise N — compiler version.** Change the app toolchain to another baseline in a copy and explain why plugin code compatibility with the Gradle JVM is independent of the app's Java target.

**Exercise O — anti-pattern.** A team puts `gradleApi()` and build-tool JUnit into `app:implementation`. Create a checklist identifying which dependencies should move to `build-logic`/test/tool configurations.

### Self-check questions

1. In which two phases/contexts do build logic and application code run?
2. Why does `build-logic.dependencies.implementation(Guava)` not automatically enter `app` `runtimeClasspath`?
3. What is `buildSrc` used for by Gradle?
4. How does `build-logic` differ from a `:build-logic` subproject?
5. When does `pluginManagement.includeBuild` aid plugin resolution?
6. How does `pluginManagement.repositories` differ from `app.repositories`?
7. How does `buildscript.classpath` differ from `app.implementation`?
8. Why can an external plugin ID differ from Maven implementation coordinates?
9. Which API lets a plugin explicitly add a dependency to an application?
10. When a plugin adds to `implementation`, which plugin must have created that configuration?
11. Why does the app using Commons Lang still run while the plugin uses Guava?
12. Which command inspects the app's runtime graph?
13. Which command inspects the `build-logic` project's runtime graph?
14. Within which scope does `dependencyInsight` help debug version selection?
15. Does `gradlePluginPortal()` automatically allow the app to download Maven libraries?
16. Is `app`'s `testImplementation` available to plugin tests?
17. Which build's dependency scope does Gradle TestKit normally belong to?
18. Does a root version catalog automatically appear in an included build?
19. Does sharing a version catalog mean sharing a dependency graph?
20. Does an annotation processor automatically become an app runtime library?
21. Why check the JVM running Gradle when a plugin throws `UnsupportedClassVersionError`?
22. Why doesn't the app's toolchain version dictate the plugin classpath?
23. If Guava reports a CVE in the plugin, can it be ignored because the app does not use it?
24. Which configuration behaviors should a convention plugin test?
25. Can running `--refresh-dependencies` fix a missing project plugin ID?
26. When should repeated logic move from root `subprojects` into a convention plugin?
27. How do you prove a library is absent from the main app runtime graph?
28. If a helper needs to be used in both the app and the plugin, how should that library be organized?

**Official documentation:**
- [Gradle — Sharing Build Logic using buildSrc](https://docs.gradle.org/current/userguide/sharing_build_logic_between_subprojects.html)
- [Gradle — Best Practices for Structuring Builds](https://docs.gradle.org/current/userguide/best_practices_structuring_builds.html)
- [Gradle — Working with Plugins](https://docs.gradle.org/current/userguide/plugins_intermediate.html)
- [Gradle — Gradle Plugin Development Plugin](https://docs.gradle.org/current/userguide/java_gradle_plugin.html)
- [Gradle — Declaring Repositories Basics](https://docs.gradle.org/current/userguide/declaring_repositories_basics.html)
- [Gradle — Composite Builds](https://docs.gradle.org/current/userguide/composite_builds.html)
- [Gradle — Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html)

**Remember:** `build-logic`, `buildSrc`, `buildscript.classpath`, and plugin resolution serve **the Gradle build**, whereas `app:implementation`/`runtimeOnly`/`testImplementation` serve **each Java project's respective classpaths**. Plugin dependencies **are not automatically copied into the application**; they enter the app graph only when explicitly declared by the plugin or app. Place libraries in the right project/configuration, configure repositories in the right scope, inspect `dependencies`/`dependencyInsight` on both builds, and test both the application and the convention plugin independently.