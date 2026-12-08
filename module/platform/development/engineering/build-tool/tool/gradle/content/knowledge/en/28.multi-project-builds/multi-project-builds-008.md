# Avoiding `afterEvaluate`, Implicit Configuration Ordering, and Accessing Other Projects' Internals

**Topic:** Build Tool Gradle  
**Knowledge Group:** Multi-Project Builds

## Learning Objectives

After this lesson, you will be able to:

1. Understand Gradle's three phases—**initialization – configuration – execution**—and distinguish **project evaluation order** from **task execution order**.
2. Explain what **`Project.afterEvaluate`** does, what it does not do, and why overusing it creates hard-to-control configuration dependencies.
3. Spot anti-patterns: root **`allprojects`/`subprojects` configuration injection**, **`evaluationDependsOn`**, `rootProject.ext`/`version`, **`project(':core').tasks`/`extensions`/`configurations`**, `tasks.getByName`, and premature `Provider.get`.
4. Distinguish **declaring a project dependency** via `implementation project(':core')` from **directly reading mutable `Project` state** of another project.
5. Use **`pluginManager.withPlugin`**, **`tasks.register`**, **`tasks.named`**, **`configureEach`**, **`Provider`**, and managed task inputs/outputs instead of unnecessary lifecycle callbacks.
6. Share a Java 17 toolchain, compiler encoding, and build conventions via a **precompiled Groovy convention plugin** in included build **`build-logic`**, applied individually by each module.
7. Build a **Gradle Groovy DSL + Java 17** project with `:core` and `:app`, running the program with deterministic stdout without `afterEvaluate`, `evaluationDependsOn`, or reading another project's internal tasks.
8. Know when to use a **task path string** to schedule a lifecycle task, and when to use an **outgoing variant + artifact dependency** to pass files between projects.
9. Practice the **`consumable` / `dependencyScope` / `resolvable` configurations** model in Gradle 9.9 to deliver a guide ZIP from `:core` to `:app` without knowing the producer's internal output directory.
10. Understand **Isolated Projects** (incubating in Gradle 9.9), **Configuration Cache**, Configuration on Demand, and parallelism: which APIs restrict cross-project state access.
11. Diagnose errors such as **cannot access Project state on another project**, late `afterEvaluate` registration, task not found, missing archive producer, mismatched variant attributes, and missing task dependencies.
12. Build a migration checklist for moving large multi-project builds from implicit configuration to explicitly declared contracts.

**Core principle:** Every project **configures its own tasks, extensions, dependencies, and artifacts**. Other projects communicate via **dependency management and outgoing variants**; use task paths only for orchestration when no data is consumed. When shared conventions are needed, use a **convention plugin** applied by each project itself, rather than having a root script mutate other projects.

## 1. Gradle Multi-Project Builds Are Not a Linear Chain of `build.gradle` Files

An invocation:

~~~bash
./gradlew :app:run
~~~

goes through these phases:

~~~text
1. INITIALIZATION
   settings.gradle:
       rootProject.name
       include('core','app')
       pluginManagement { includeBuild('build-logic') }

2. CONFIGURATION
   Gradle creates/configures the Project model and tasks
       :core (java-library)
       :app (application)
   Resolves dependencies and constructs the needed task graph

3. EXECUTION
   Executes tasks per the graph and up-to-date/cache state
       producer outputs if needed
       :app:compileJava
       :app:run
~~~

During the configuration phase, Gradle **does not run Java task actions** merely upon seeing `tasks.register` or a `plugins` block. When the execution phase begins, Gradle evaluates **task dependencies**, inputs/outputs, and caches to decide which tasks must run.

### 1.1. Project evaluation vs. task execution

| Activity | Phase | Meaning |
|---|---|---|
| `include('core','app')` | Initialization | Two project paths exist |
| Apply `java-library` to `:core` | Configuration | Registers the Java model in core |
| Apply `application` to `:app` | Configuration | Registers the Java model and `run` task |
| `dependencies { implementation project(':core') }` | Configuration | App requests core's Java component/variant |
| `tasks.register('generateDoc')` | Configuration | Returns a `TaskProvider`; task is not necessarily realized |
| `:core:compileJava` | Execution | Produces core classes if needed |
| `:app:compileJava` | Execution | Compiles app using the selected compile classpath |
| `:app:run` | Execution | Runs `Main.main` if the task executes |

**There is no general rule that a project listed earlier in settings must execute all its tasks before another project.** Project evaluation order and task execution ordering are two separate concepts.

For example, core must compile before app when app needs core's classes because of the **dependency graph**. If one `build.gradle` happens to evaluate before another, that does not replace a dependency contract.

### 1.2. Forms of hidden coupling

A build may work on a developer's laptop yet struggle to scale when it contains:

- Root `build.gradle` applying plugins to subprojects via `subprojects { apply plugin: ... }`.
- `:app` reading `rootProject.ext.javaLevel` or `rootProject.version`.
- `:app` calling `project(':core').tasks.named('jar').get()` to grab a file.
- Root or a plugin using `afterEvaluate` assuming plugins/tasks have already appeared.
- A module calling `evaluationDependsOn(':core')` and reading a mutable extension from core.
- A custom task reading `../core/build/generated/...` without declaring a producer artifact.
- Task configuration calling `getByName` or `TaskProvider.get()`, forcing eager task realization.
- “Waiting for another project to finish” expressed via sleep, callbacks, include order, or forced evaluation.

**Risk:** Projects become sensitive to internal configuration registration and timing. That blocks configuration avoidance, caching, parallelism, and specifically violates Isolated Projects restrictions when reading another project's mutable state.

## 2. What Does `afterEvaluate` Do, and What Does It Not Do?

`Project.afterEvaluate(Closure/Action)` registers a callback **that runs after the target project has been evaluated**. It still belongs to the **configuration phase**, not the execution phase.

Example:

~~~groovy
afterEvaluate {
    println 'Project build script evaluation finished'
}
~~~

This callback:

- Runs after **that project's** own build script finishes evaluating, if registered in time.
- Does **not** wait for all subprojects to finish configuring.
- Does **not** wait for `:core:jar`, `:app:compileJava`, or `:app:run` to execute.
- Does **not** allow one project to access another project's mutable state when Isolated Projects is enabled.
- Does **not** resolve producer/consumer task dependencies.
- Does **not** guarantee a plugin created the task/extension your code looks for if that plugin was never applied.

### 2.1. Common pattern to avoid

~~~groovy
// Anti-pattern used in Java builds.
afterEvaluate {
    tasks.getByName('compileJava').options.encoding = 'UTF-8'
}
~~~

Issues:
1. `getByName` is an eager API, forcing the task object to be realized.
2. The reason for deferring is unclear: merely checking that the Java Plugin is present suffices.
3. The callback might be registered after the project has already evaluated.
4. Inside a lazy task configuration action, `afterEvaluate` may be incompatible with the task lifecycle.
5. Configuration becomes hard to read because you must check both `build.gradle` and callbacks to see the final value.
6. Another plugin may configure the property in a different order than you assumed.

**Replace with:**

~~~groovy
pluginManager.withPlugin('java') {
    tasks.named('compileJava', JavaCompile) {
        options.encoding = 'UTF-8'
    }
}
~~~

The callback reacts **when the Java Plugin appears in the same project**, rather than waiting for “everything” to finish. `tasks.named` keeps task configuration lazy.

If the file already has:

~~~groovy
plugins {
    id 'java'
}
~~~

then usually all you need is:

~~~groovy
tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
}
~~~

No callback is required, since the Java plugin was already applied via the `plugins` block.

### 2.2. Why can `afterEvaluate` fail when using task configuration avoidance?

`tasks.register` returns a **`TaskProvider`**. Its configuration closure may execute only when the task is realized, later than project evaluation. If inside that closure you call `project.afterEvaluate`, Gradle can throw an error stating the callback cannot be registered because the project is already evaluated.

~~~groovy
// Anti-pattern. Do not copy into a real build.
tasks.register('lateTask') {
    afterEvaluate {
        println 'Too late for this kind of lifecycle wiring'
    }
}
~~~

Do not fix this by eagerly realizing all tasks or calling `task.get()` just to make `afterEvaluate` run earlier. **Move values into `Provider`s, plugin callbacks, or properly timed task configurations.**

### 2.3. Is `afterEvaluate` forbidden in every Gradle mode?

**No.** The API still exists. Some legacy plugins use it in special situations needing to aggregate settings once a `Project` is evaluated. However, Gradle's Task Configuration Avoidance documentation explicitly warns against mixing `afterEvaluate` with lazy task registration.

Do not turn a design critique into a false rule claiming “seeing `afterEvaluate` guarantees the build fails” or “Configuration Cache always forbids every `afterEvaluate`”. Evaluate per API and Gradle version. Still, for standard multi-project Java builds, **convention plugins + `TaskProvider` + dependencies** form a much sturdier architecture.

## 3. `evaluationDependsOn` and Implicit Configuration Ordering

A snippet in `:app/build.gradle` might look like:

~~~groovy
// Anti-pattern: forcing core evaluation just to read a property.
evaluationDependsOn(':core')
def otherVersion = project(':core').version
~~~

`evaluationDependsOn(':core')` tells Gradle to evaluate `:core` before the current project. It does **not** establish a dependency requiring core's Java classes or JAR to be built before app compiles.

Even if the code stops throwing “core has not been evaluated yet”, the design flaws remain:

- `:app` reads **mutable `Project.version` of `:core`**.
- `:app` knows and depends on `:core`'s internal configuration.
- The build gains configuration-order coupling.
- Isolated Projects still reports a violation when `:app` reads cross-project mutable state.
- Projects must evaluate eagerly, potentially hurting optimizations.
- Fix the contract properly rather than patching evaluation order.

### 3.1. Distinguish what is actually being waited on

| What Do You Need? | Appropriate Solution |
|---|---|
| Java classes or API of `:core` | `dependencies { implementation project(':core') }` |
| ZIP, schema, generated sources from `:core` | Consumable outgoing variant and consumer resolvable dependency |
| Java 17/encoding across multiple projects | Convention plugin applied by each project itself |
| Shared config value like release version | Gradle property/`Provider` read from the current project |
| A lifecycle task in another project must run | `dependsOn(':core:check')` if only scheduling is needed |
| Java plugin applied before configuring `compileJava` | `plugins` block or `pluginManager.withPlugin('java')` |
| Task registered but not yet realized | `TaskProvider`/`tasks.named`/`configureEach` |
| Generated file read after producer runs | Output property and `Provider`-backed wiring, via variant if cross-project |

**Do not use `evaluationDependsOn` to fix a missing task dependency.** Their names sound similar, yet they solve completely different problems.

### 3.2. Do not confuse `include` order

~~~groovy
include('core', 'app')
~~~

lists the build's projects. It is not a contract saying “core finishes configuration and execution before app”. Reordering `include` statements is not a fix for missing dependencies, especially when configuration isolation or parallelism is enabled.

## 4. Project Dependencies vs. Directly Accessing `Project` State

### 4.1. Valid project dependency

~~~groovy
// app/build.gradle
dependencies {
    implementation project(':core')
}
~~~

Gradle models a **module dependency**. `:core` exposes appropriate Java components/variants, and Gradle selects the artifacts required on app's compile/runtime classpaths. `JavaCompile` and producer outputs are wired through the dependency model.

This is **not** app reading `:core.tasks` or `:core.extensions`. Gradle is explicitly designed to allow dependency declarations between projects.

### 4.2. Cross-project mutable state access

~~~groovy
// Anti-pattern in :app.
def jarTask = project(':core').tasks.named('jar')
def archive = jarTask.get().archiveFile.get().asFile

tasks.register('inspectCoreJar') {
    inputs.file(archive)
    doLast {
        println archive.name
    }
}
~~~

Issues:
- `project(':core').tasks` is mutable state belonging to another `Project`.
- `jarTask.get()` eagerly realizes the task instead of staying lazy.
- Capturing a fixed file path early can fail when tools/plugin variants change.
- App knows core's internal task names and archive details.
- Declaring `inputs.file(File)` alone does not guarantee proper producer wiring or build dependencies.
- Isolated Projects **forbids** accessing another project's `tasks` container like this.

If app only wants the Java API: **`implementation project(':core')`** suffices. If it needs a file besides a Java JAR: use an **outgoing artifact/variant** (section 7).

### 4.3. Cross-project configuration from root is also coupling

~~~groovy
// root/build.gradle — illustrative anti-pattern.
subprojects {
    apply plugin: 'java'
    tasks.withType(JavaCompile) {
        options.encoding = 'UTF-8'
    }
}
~~~

Root **injects** configuration into subprojects. Looking at `:app/build.gradle`, a reader cannot tell why the Java plugin or those options appear. A documentation-only module also gets the Java plugin applied unnecessarily.

Gradle now recommends **convention plugins** over `allprojects`/`subprojects` configuration injection. Each module applies plugins describing the conventions it actually needs.

### 4.4. Not all `rootProject` getters behave identically

Under Isolated Projects:

| Reading from `:app` | General Status |
|---|---|
| `rootProject.version` | Mutable state of another `Project`, restricted |
| `rootProject.group` | Mutable state, restricted |
| `rootProject.ext.anything` | Mutable extra properties, restricted |
| `rootProject.tasks`/`extensions`/`configurations` | Mutable containers, restricted |
| `rootProject.layout`/`providers` | Mutable service state, restricted |
| `rootProject.path`/`name` | Immutable project identity, generally allowed |
| `rootProject.projectDir`/`rootDir` | Immutable location info, generally allowed |

Do not say “every `rootProject` reference is illegal”. Gradle provides an **`IsolatedProject`** view for safe immutable metadata when genuinely required. Even so, **prefer not using `Project` objects as a data-passing channel between modules**.

## 5. Proper Convention Sharing: Convention Plugins

Conventions are shared build behaviors, such as:
- Java 17 toolchain.
- UTF-8 compiler encoding.
- JUnit/quality checks.
- Group/version naming policies.
- Javadoc/packaging/release practices.
- Custom task/extension defaults.

Instead of root configuring many child projects, package these policies into a **precompiled convention plugin**. Each project declares which plugins it needs.

### 5.1. `buildSrc` vs. included build `build-logic`

| Feature | `buildSrc` | Included Build `build-logic` |
|---|---|---|
| Loading into main build | Auto-detected `buildSrc` directory | Declared via `includeBuild` in settings |
| Startup speed | Fast for small projects/prototypes | Needs a few settings/build-logic files |
| Build logic separation | Present, but classpath impact is wide | Clearer independent build boundary |
| Reuse/testing/publishing | Possible | Suited for scaling or publishing |
| Current recommendation | Reasonable for simple code | Generally preferred for large multi-project builds |

Gradle's **Best Practices for Structuring Builds** recommends an included build **`build-logic`** in many scenarios for clarity and flexibility. That does not mean `buildSrc` is removed or every project must migrate overnight.

### 5.2. Plugin ID comes from the filename

A file:

~~~text
build-logic/src/main/groovy/company.java17-conventions.gradle
~~~

is compiled by `groovy-gradle-plugin` into a plugin with ID:

~~~text
company.java17-conventions
~~~

Consumer applies it:

~~~groovy
plugins {
    id 'company.java17-conventions'
}
~~~

This is a **precompiled script plugin**. Do not confuse it with legacy script plugins using **`apply from:`**, which have a different mechanism and structure.

## 6. Complete Lab: Gradle Groovy DSL + Java 17

Goal: build Java library `:core` and Java application `:app`, share toolchain/encoding via a convention plugin, use a **project dependency**, and run with deterministic output. Use no `afterEvaluate`, `evaluationDependsOn`, root `subprojects {}`, or cross-project task lookups.

### 6.1. Structure

~~~text
decoupled-projects-lab/
├── settings.gradle
├── gradle.properties
├── gradlew                       # if Wrapper is generated
├── gradlew.bat
├── gradle/wrapper/...
├── build-logic/
│   ├── settings.gradle
│   ├── build.gradle
│   └── src/main/groovy/company.java17-conventions.gradle
├── core/
│   ├── build.gradle
│   ├── API-GUIDE.md               # used in the advanced section
│   └── src/main/java/demo/core/Greetings.java
└── app/
    ├── build.gradle
    └── src/main/java/demo/app/Main.java
~~~

Requires a Java 17 JDK/toolchain and a compatible Gradle Wrapper. If no Wrapper exists yet, run **`gradle wrapper`** with an installed Gradle from the project root, then use `./gradlew` or `.\gradlew.bat`. The advanced custom configurations section uses Gradle 9.9 APIs.

### 6.2. `settings.gradle` of the main build

~~~groovy
pluginManagement {
    includeBuild('build-logic')
}

rootProject.name = 'decoupled-projects-lab'
include('core', 'app')
~~~

- `pluginManagement.includeBuild` makes the local convention plugin available in the `plugins` DSL.
- `include` registers only **the two projects `:core` and `:app`** in the main build.
- `build-logic` is an **included build**, not subproject `:build-logic`.
- Do not configure child Java tasks inside settings.
- Do not force evaluation order.

### 6.3. `gradle.properties` at main root

~~~properties
releaseVersion=1.0.0
~~~

Gradle properties are read by projects in the main build via **`providers.gradleProperty('releaseVersion')`** using a project-local API. This differs from `:app` reading **`rootProject.version`** or **`rootProject.ext`**.

### 6.4. `build-logic/settings.gradle`

~~~groovy
rootProject.name = 'build-logic'
~~~

An included build has its own settings; do not include `core`/`app` here.

### 6.5. `build-logic/build.gradle`

~~~groovy
plugins {
    id 'groovy-gradle-plugin'
}
~~~

`groovy-gradle-plugin` is a core Gradle plugin for compiling precompiled Groovy DSL script plugins. The lab uses no external plugin repositories for build logic.

### 6.6. `build-logic/src/main/groovy/company.java17-conventions.gradle`

~~~groovy
plugins {
    id 'java'
}

// Each project applying the plugin configures itself.
group = 'edu.example'
version = providers.gradleProperty('releaseVersion').get()

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
}
~~~

**Why is `afterEvaluate` unnecessary here?**
- The Java plugin is applied directly in the convention script's `plugins` block.
- The `java` extension is immediately ready for toolchain configuration.
- `configureEach` applies rules to every `JavaCompile` task in **the receiving project**, without eagerly realizing all tasks.
- Release version is fetched via a project property rather than reading root `Project` state.
- Plugin code never touches `project(':other').tasks`.

**Why is `.get()` still present here?** `releaseVersion` is a project property already available at configuration time and used to set **`Project.version`**. This is not calling `TaskProvider.get()` to grab an unbuilt output. For task outputs or generated files, keep `Provider`s lazy and use task properties/file collections instead of calling `.get()` early.

### 6.7. `core/build.gradle`

~~~groovy
plugins {
    id 'java-library'
    id 'company.java17-conventions'
}
~~~

`java-library` gives `:core` consumable Java variants (API/runtime); the convention plugin provides Java 17/encoding/group/version. Root does not need to set up tasks on core's behalf.

### 6.8. `core/src/main/java/demo/core/Greetings.java`

~~~java
package demo.core;

/**
 * Small greeting API used in the Gradle multi-project example.
 *
 * @since 1.0.0
 */
public final class Greetings {
    private Greetings() {
    }

    /**
     * Greets a non-empty name after trimming leading/trailing whitespace.
     *
     * @param name recipient name
     * @return greeting string
     * @throws IllegalArgumentException if name is null or blank
     */
    public static String hello(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("name must not be blank");
        }
        return "Hello, " + name.strip() + "!";
    }

    /**
     * Doubles an integer with overflow checking.
     *
     * @param value input value
     * @return twice the input
     * @throws ArithmeticException if overflow occurs
     */
    public static int twice(int value) {
        return Math.multiplyExact(value, 2);
    }
}
~~~

Valid Java 17 code. For `" Lan "`, `hello` returns `"Hello, Lan!"`. For `3`, `twice` returns `6`. The class depends on no external libraries.

### 6.9. `app/build.gradle`

~~~groovy
plugins {
    id 'application'
    id 'company.java17-conventions'
}

application {
    mainClass = 'demo.app.Main'
}

dependencies {
    implementation project(':core')
}
~~~

**This is the most important part of the lab:**
- `:app` declares only an explicit **project dependency**.
- No `project(':core').tasks`/`getExtensions`/`getByName`.
- Gradle picks the Java compile/runtime variants and wires producer task dependencies.
- App does not need to know whether `:core` uses a JAR or a classes directory on its compile classpath.
- The `application` plugin creates task `:app:run`.

### 6.10. `app/src/main/java/demo/app/Main.java`

~~~java
package demo.app;

import demo.core.Greetings;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(Greetings.hello(" Lan "));
        System.out.println("twice=" + Greetings.twice(3));
    }
}
~~~

App calls only the library's public API without reading `:core`'s build-model internals.

### 6.11. Running the example

Linux/macOS at main root:

~~~bash
./gradlew :app:run --quiet
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat :app:run --quiet
~~~

**Exact two stdout lines printed by `Main.main`:**

~~~text
Hello, Lan!
twice=6
~~~

If the machine lacks a JDK 17 toolchain or the Gradle Wrapper does not support the environment, the build can fail before `Main.main`; fix Java toolchain installation/provisioning—never insert `evaluationDependsOn` to treat a JDK error.

### 6.12. Inspecting the task graph and project dependencies

~~~bash
./gradlew :app:run --dry-run --console=plain
./gradlew :app:compileJava --console=plain
./gradlew :app:dependencies --configuration compileClasspath
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew :core:outgoingVariants
~~~

- `--dry-run` only **lists the planned task graph** without running Java.
- `compileClasspath` includes the project dependency on `:core`, and Gradle picks the appropriate Java variant.
- `runtimeClasspath` also includes `:core` so app runs the latest implementation.
- `:core:outgoingVariants` shows the Java component variants core publishes.
- **Do not claim `:core:jar` must always run before `app:compileJava`**; Gradle can choose the classes output variant to skip unnecessary JAR packaging.
- Order among independent tasks may vary depending on Gradle version and parallelism.

### 6.13. Changing internal logic without changing the API

In `Greetings.hello`, temporarily change:

~~~java
return "Hi, " + name.strip() + "!";
~~~

Leave `app/Main.java` untouched and run:

~~~bash
./gradlew :app:run --quiet
~~~

**Stdout:**

~~~text
Hi, Lan!
twice=6
~~~

The project dependency model guarantees app runs with the current version of the library. When the public ABI of `Greetings` is unchanged and other inputs are stable, Gradle can even use **compile avoidance** to skip recompiling app, while app's runtime still reflects the updated implementation.

Before continuing to other exercises, revert the line back to:

~~~java
return "Hello, " + name.strip() + "!";
~~~

### 6.14. Verifying independent project configuration

Run:

~~~bash
./gradlew :core:classes
./gradlew :app:classes
./gradlew :app:run --console=plain
~~~

Each task uses the model of its owning project; task dependencies are managed by Gradle. No parent script needs to force core evaluation before app via `afterEvaluate` or `evaluationDependsOn`.

## 7. Passing Data Between Projects: Use Variants, Not `Project.tasks`

A project dependency **`implementation project(':core')`** suffices for consuming a **Java API**. Sometimes, however, a consumer needs a **guide ZIP, JSON schema, generated sources, or data resources** from a producer.

The following is an **anti-pattern** in `:app`:

~~~groovy
// Do not use: accesses an internal task provider of another Project.
def zipPath = project(':core')
        .tasks.named('apiGuideZip')
        .get().archiveFile.get().asFile

tasks.register('copyGuide', Copy) {
    from(zipPath)
    into(layout.buildDirectory.dir('collected-guide'))
}
~~~

It can:
- Violate Isolated Projects by reading `:core.tasks`.
- Realize the producer task prematurely.
- Couple app to core's internal task names and archive paths.
- Pass only a raw `File`, failing to express an artifact variant or producer contract.
- Break easily when `:core` changes output paths or task plugins.

**Proper approach:** `:core` publishes an **outgoing variant**, and `:app` declares a **project dependency** with matching attributes. Gradle automatically brings the producer artifact into the task graph.

### 7.1. Advanced section for Gradle 9.9

The factory APIs **`configurations.consumable`**, **`dependencyScope`**, and **`resolvable`** are marked **incubating** in current Gradle documentation. Use Gradle 9.9 for the following section and verify compatibility on older versions.

This section **extends the existing project** from section 6 without modifying `settings.gradle` or the convention plugin.

### 7.2. `core/API-GUIDE.md`

~~~markdown
# Core API Guide

The demo.core.Greetings class has two public methods:

- hello(name) returns a greeting for a nonblank recipient.
- twice(value) multiplies an integer by two with overflow checking.

This guide is published as a separate outgoing ZIP artifact.
~~~

The file sits at **`core/API-GUIDE.md`**. It is not a Java source file and is not automatically included in the binary JAR.

### 7.3. Append to `core/build.gradle`

Keep the `plugins` block intact. Add:

~~~groovy
// Producer owns the task and output.
def apiGuideZip = tasks.register('apiGuideZip', Zip) {
    archiveFileName.set('api-guide.zip')
    destinationDirectory.set(layout.buildDirectory.dir('guides'))
    from('API-GUIDE.md')
}

// Producer variant selected via an attribute distinct from
// standard Java JAR/classes variants.
configurations.consumable('apiGuideElements') {
    attributes {
        attribute(
            org.gradle.api.attributes.LibraryElements.LIBRARY_ELEMENTS_ATTRIBUTE,
            objects.named(
                org.gradle.api.attributes.LibraryElements,
                'api-guide-zip'
            )
        )
    }
}

artifacts {
    add('apiGuideElements', apiGuideZip)
}
~~~

**Explanation:**
- `tasks.register` returns a `TaskProvider`; the ZIP does not run during configuration.
- `archiveFileName` and `destinationDirectory` specify **`core/build/guides/api-guide.zip`**.
- A `consumable` configuration **exposes artifacts to consumers**, not for core to resolve itself.
- `LibraryElements=api-guide-zip` distinguishes the custom ZIP from binary Java variants.
- `artifacts.add(..., apiGuideZip)` links the artifact to the producer `TaskProvider`; Gradle infers the task dependency when a consumer resolves it.

### 7.4. Append to `app/build.gradle`

~~~groovy
// Configuration for declaring the dependency; never resolved directly.
def guideRequests =
        configurations.dependencyScope('guideRequests').get()

// Configuration strictly for resolving the matching artifact.
def guideFiles = configurations.resolvable('guideFiles') {
    extendsFrom guideRequests
    attributes {
        attribute(
            org.gradle.api.attributes.LibraryElements.LIBRARY_ELEMENTS_ATTRIBUTE,
            objects.named(
                org.gradle.api.attributes.LibraryElements,
                'api-guide-zip'
            )
        )
    }
}.get()

dependencies {
    add('guideRequests', project(':core'))
}

tasks.register('collectGuide', Copy) {
    from(guideFiles)
    into(layout.buildDirectory.dir('collected-guide'))
}
~~~

**Mechanism:** app requests project `:core` through dependency management with the ZIP variant attribute. Gradle resolves core's **`apiGuideElements`** and executes the producer artifact task before `Copy` reads the file. App never touches `:core.tasks` or `:core.layout`.

**Note:** `.get()` on the configuration factories above retrieves **`:app`'s own `Configuration` object** to declare the graph—not a `TaskProvider` of another `Project`. Never call `Configuration.getFiles()` during configuration time; resolution is deferred until the task actually needs the files.

### 7.5. Run and verify

Linux/macOS:

~~~bash
./gradlew :app:collectGuide --console=plain
jar --list --file app/build/collected-guide/api-guide.zip
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat :app:collectGuide --console=plain
jar --list --file app\build\collected-guide\api-guide.zip
~~~

ZIP entries should contain:

~~~text
API-GUIDE.md
~~~

Using Gradle reports:

~~~bash
./gradlew :core:outgoingVariants --variant apiGuideElements
./gradlew :app:resolvableConfigurations --configuration guideFiles
~~~

Observe both producer and consumer attributes matching **`api-guide-zip`**, and the outgoing artifact bound to task `apiGuideZip`.

### 7.6. When variant matching finds no artifact

A consumer requesting `LibraryElements=api-guide-zip` when the producer publishes no compatible variant receives a **variant selection/resolution error**, rather than silently receiving a JAR meant for another purpose.

Check:
- Is task `apiGuideZip` registered in `:core`?
- Does the producer configuration have **`canBeConsumed=true`**?
- Did `artifacts.add` attach the proper task provider?
- Do producer/consumer attribute names, types, and values match?
- Does the consumer configuration have **`canBeResolved=true`**?
- Does the project dependency point to `':core'`?
- Does the `Copy` task receive the `FileCollection` `guideFiles`, rather than reading an out-of-graph path string?

**Never use `evaluationDependsOn(':core')` to try to fix a variant mismatch.**

## 8. `dependsOn` with a Task Path: When Is It Reasonable?

Per Gradle Isolated Projects documentation, **referencing another project's task object** is disallowed:

~~~groovy
// Violation: accesses :core.tasks.
tasks.register('qualityGate') {
    dependsOn(project(':core').tasks.named('check'))
}
~~~

However, a **task path string** is permitted for **lifecycle aggregation**:

~~~groovy
tasks.register('qualityGate') {
    dependsOn(':core:check', tasks.named('check'))
}
~~~

This simply asks `:core:check` and `app:check` to join the graph with proper dependencies; Gradle resolves the task path without handing another `Project` object to app.

**Distinction:**
- **Permitted to use a task path** when you only need to schedule/orchestrate lifecycle tasks.
- **Do not use a task path alone** when a consumer must read producer outputs.
- **Not every cross-project dependency is forbidden**; Gradle provides official dependency contracts.

### 8.1. `dependsOn` vs. `mustRunAfter` and `evaluationDependsOn`

| API | What It Actually Guarantees |
|---|---|
| `dependsOn(':core:check')` | Adds task `:core:check` as a scheduled dependency |
| `mustRunAfter(':core:check')` | Constrains order only if both tasks are already scheduled |
| `shouldRunAfter(':core:check')` | Soft ordering preference when possible |
| `finalizedBy(otherTask)` | Registers a lifecycle finalizer task |
| `evaluationDependsOn(':core')` | Forces **project evaluation** to run first, not task execution |
| `implementation project(':core')` | Depends on the Java component/variant of project `:core` |
| Dependency on an outgoing variant | Depends on a specific producer artifact via dependency resolution |

Do not use `mustRunAfter` expecting `:core:jar` to definitely run; do not use `evaluationDependsOn` expecting an output file to exist yet. When a consumer genuinely needs a producer file, an **artifact dependency** is the right relationship.

## 9. `Provider` and `TaskProvider`: Avoiding Eager Access

A `TaskProvider` holds a lazy reference to a registered task. Inside **the same project**:

~~~groovy
def generateDoc = tasks.register('generateDoc') {
    def output = layout.buildDirectory.file('generated/message.txt')
    outputs.file(output)

    doLast {
        def target = output.get().asFile
        target.parentFile.mkdirs()
        target.text = 'Hello from Gradle\n'
    }
}

tasks.register('collectDoc', Copy) {
    from(generateDoc)
    into(layout.buildDirectory.dir('collected'))
}
~~~

This is an **alternative within-project snippet**, not a mandatory part of the main lab. It shows:
- `generateDoc` is a `TaskProvider`.
- Output file is declared rather than writing to an untracked file.
- `Copy.from(TaskProvider)` receives the producer output/files so Gradle can infer the dependency.
- Generated files are not read during the configuration phase.
- Another project's `Project.tasks` is never accessed.

**Do not confuse:** `doLast` runs only during execution; calling `TaskProvider.get()` realizes the task, yet does not run `doLast`.

### 9.1. Eager patterns to avoid

~~~groovy
// Anti-pattern:
def taskInstance = tasks.getByName('generateDoc')
def filePath = tasks.named('generateDoc').get()
~~~

Both eagerly realize the task. If you only need `dependsOn` or task outputs, keep the **`TaskProvider`** and use lazy properties.

### 9.2. `tasks.withType.configureEach`

~~~groovy
tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
}
~~~

Every `JavaCompile` task in the **current project** is configured when realized. No `afterEvaluate` is needed to wait for plugins to register tasks.

### 9.3. When a plugin is applied later

~~~groovy
pluginManager.withPlugin('java') {
    tasks.named('compileJava', JavaCompile) {
        options.encoding = 'UTF-8'
    }
}
~~~

`withPlugin` reacts to the Java Plugin; it does not apply it. If a convention plugin definitely needs the Java model, apply **`id 'java'`** upfront as in the lab, avoiding callbacks.

### 9.4. Build script reading a generated file too early

~~~groovy
// Anti-pattern: file may not exist yet during the configuration phase.
def content = file('build/generated/data.txt').text
~~~

Even if wrapped in `afterEvaluate`, a generated file still may not exist because **task actions have not run yet**. Properly give the producer `@OutputFile`/`@OutputDirectory`, give the consumer `@InputFile`/`@InputFiles` with a `Provider`-backed file property, and across projects use an artifact dependency contract.

## 10. Versions and Common Properties Without `rootProject.ext`

An older setup:

~~~groovy
// root/build.gradle
ext.javaLevel = 17

// :app/build.gradle — anti-pattern
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(rootProject.ext.javaLevel)
    }
}
~~~

`:app` is reading the root `Project`'s extra properties (mutable state). Replace it with a Gradle property in **root `gradle.properties`**:

~~~properties
javaLevel=17
~~~

and from the **current project** or convention plugin:

~~~groovy
def javaLevel = providers.gradleProperty('javaLevel')
        .map { Integer.parseInt(it) }

java {
    toolchain {
        languageVersion = javaLevel.map {
            JavaLanguageVersion.of(it)
        }
    }
}
~~~

This is an **alternative** to the hardcoded Java 17 config in the lab—do not paste both together.

**Significance:**
- `providers` belongs to the target project.
- The value flows into the Java extension via a `Provider`.
- No references to `rootProject.ext` or `otherProject.extensions`.
- Easy to override by property, environment variable, or CI policy in the right scope.
- Imposes no evaluation order.

**Do not conflate `Project.version` with a root Gradle property:** a plugin can set `Project.version` of its own target project from `providers.gradleProperty('releaseVersion')`, as in the lab. Reading `rootProject.version` from a child project is a separate ownership issue.

## 11. Isolated Projects: What Is Restricted?

As of Gradle 9.9, **Isolated Projects is an incubating feature** (promoted from experimental to incubating in Gradle 9.7). It allows projects to be configured in parallel, isolated from the mutable state of other projects.

Test it if your Gradle Wrapper supports it:

~~~bash
./gradlew :app:run --isolated-projects
~~~

or in `gradle.properties`:

~~~properties
org.gradle.isolated-projects=true
~~~

**It is not mandatory to enable it in every production build immediately**, as the feature is incubating and parts of the plugin ecosystem may still need migration.

### 11.1. Disallowed cross-project mutable state accesses

Inside `:app` configuration logic, the following accesses are problematic:

- `project(':core').tasks`.
- `project(':core').extensions`.
- `project(':core').configurations`.
- `project(':core').plugins`.
- `project(':core').repositories`.
- `project(':core').layout` or `providers`.
- `rootProject.version`.
- `rootProject.group`.
- `rootProject.ext`.
- `project(':core').buildDir`.

Those are **mutable states** of another project. Isolated Projects can report violations even when code **only reads** rather than mutates them.

Example:

~~~groovy
// :app/build.gradle — Isolated Projects violation.
def sharedVersion = rootProject.version
~~~

The error may report that project `:app` cannot access `Project.version` on project `':'`.

### 11.2. Immutable information allowed, yet still best kept limited

Some metadata is set in settings and immutable afterward:
- `name`, `displayName`, `path`, `buildTreePath`, `depth`.
- `projectDir`, `buildFile`, `rootDir`.
- Project tree structure as immutable identity info.

**Do not assume every getter on `Project` is illegal.** Gradle exposes an **`IsolatedProject`** API (via `project.isolated`) providing only safe data when external project identity is genuinely needed.

Conversely, **`version`/`group`/`buildDir`/`layout`** are mutable state; never assume they are immutable merely because authors rarely change them.

### 11.3. Task paths and project dependencies are supported contracts

- `dependsOn(':core:check')` is a task path declaration.
- `implementation project(':core')` is a project dependency declaration.
- Outgoing variants are artifact producer contracts.

They do not require app to directly read or mutate `:core.tasks` or `:core.extensions`.

### 11.4. Current limitations

Current Gradle Isolated Projects:
- Can configure projects in parallel, subject to parent/child constraints.
- **All projects are still configured**, not solely those on the task dependency path.
- Configuration on Demand is ignored when Isolated Projects is enabled.
- Parallelism is governed by `org.gradle.workers.max`.
- Has additional memory trade-offs and certain limitations around plugin resolution and lifecycle callbacks.
- Violations are typically reported via the Configuration Cache problems reporting mechanism.

Do not claim Isolated Projects automatically “skips configuring unused projects” in Gradle 9.9; that confuses it with Configuration on Demand.

## 12. Configuration Cache, Isolated Projects, and `--parallel` Differ

| Mechanism | Goal | Fixes Cross-Project Coupling by Itself? |
|---|---|---|
| **Configuration Cache** | Reuses configuration results and task graph in subsequent invocations | No; enforces its own rules on task state and models |
| **Isolated Projects** | Enforces project state isolation to enable parallel configuration | Detects/prevents unsafe cross-project mutable state access |
| **`--parallel`** | Leverages concurrent task execution when the graph permits | No; task dependencies/outputs must already be accurate |
| **Configuration on Demand** | Reduces how many projects get configured for requested tasks | Limited by cross-project coupling; ignored when Isolated Projects is enabled in Gradle 9.9 |

Try each mode separately:

~~~bash
./gradlew :app:run --console=plain
./gradlew :app:run --configuration-cache --console=plain
./gradlew :app:run --isolated-projects --console=plain
./gradlew :app:run --parallel --console=plain
~~~

**A build can PASS Configuration Cache yet FAIL Isolated Projects**, because the two mechanisms check different constraints. Conversely, a build that never touches another project's mutable `Project` state can still fail Configuration Cache if a task action captures a `Project` reference.

### 12.1. Never capture `Project` inside task actions

~~~groovy
// Anti-pattern for Configuration Cache.
tasks.register('printVersionBad') {
    doLast {
        println project.version
    }
}
~~~

This is a task action using a `Project` reference during execution. For serious custom task types, declare explicit inputs:

~~~java
import org.gradle.api.DefaultTask;
import org.gradle.api.provider.Property;
import org.gradle.api.tasks.Input;
import org.gradle.api.tasks.TaskAction;

public abstract class PrintVersionTask extends DefaultTask {
    @Input
    public abstract Property<String> getReleaseVersion();

    @TaskAction
    public void printVersion() {
        getLogger().quiet("release=" + getReleaseVersion().get());
    }
}
~~~

**The Java snippet above is a custom Gradle task class**, which must be compiled in `build-logic`/`buildSrc` or a plugin project; **do not** drop it into `app/src/main/java` expecting Gradle to recognize it as a task.

In a project with this class on the build-logic classpath:

~~~groovy
tasks.register('printRelease', PrintVersionTask) {
    releaseVersion.set(providers.gradleProperty('releaseVersion'))
}
~~~

With `releaseVersion=1.0.0`, the task action prints:

~~~text
release=1.0.0
~~~

The task uses a managed `Property` and `@Input`, avoiding `Project` reads inside `@TaskAction`. This addresses Configuration Cache and task input modeling—a **different issue** from cross-project `tasks` access.

## 13. Migration Map for Common Anti-Patterns

| Current Anti-Pattern | Risk Analysis | Replacement |
|---|---|---|
| `afterEvaluate { tasks.getByName('compileJava') ... }` | Eager task realization and lifecycle coupling | `pluginManager.withPlugin` + `tasks.named` |
| `tasks.create('generateSpec')` | Eager task creation | `tasks.register` |
| `tasks.all { ... }` | Eager configuration | `tasks.configureEach` |
| `tasks.withType(JavaCompile) { ... }` | Eagerly configures matching tasks | `tasks.withType(JavaCompile).configureEach` |
| `evaluationDependsOn(':core')` | Configuration-order coupling | Project dependency / artifact contract |
| `project(':core').tasks.named('jar')` | Cross-project mutable state | Project dependency / outgoing variant |
| `rootProject.ext.sharedValue` | Cross-project mutable extra property | `providers.gradleProperty` on target |
| `rootProject.version` | Cross-project mutable state | Set version from project property via convention |
| Root `subprojects { apply plugin: ... }` | Root injects hidden configuration | Convention plugin applied by each module |
| `dependsOn(':core:generate')` + hardcoded output | Task order without artifact modeling | Outgoing artifact dependency |
| `mustRunAfter(':core:generate')` then read file | Creates no task dependency | `dependsOn` or proper data dependency |
| Read generated file during configuration | File not generated yet | `Provider` / managed input-output task properties |
| Build logic captures `Project` in `doLast` | Configuration Cache violation | Task type `@Input`/`@Output`, injected services |
| `gradle.projectsEvaluated { inspect others }` | Global mutable model coupling | Aggregation via public variants/artifacts |
| Plugin depends on apply order | Tasks/extensions may not exist yet | `withPlugin`/`withId`, plugin composition |

**Not every API in the first column is strictly forbidden by Gradle in every mode.** The table guides toward lower coupling and better compatibility with modern optimization features.

## 14. Verifiable Migration Process

### Step 1 — Record the currently working baseline

Before editing a large build, save:
- Gradle Wrapper version / JDK / toolchain.
- Task graph and project dependencies.
- Test outcomes and quality gates.
- Artifact outputs, Java stdout, and packaging.
- Configuration time / task realization profile if benchmarking performance.

Example:

~~~bash
./gradlew :app:run --console=plain
./gradlew :app:dependencies --configuration compileClasspath
./gradlew :core:outgoingVariants
~~~

### Step 2 — Search for coupling indicators

Search `build.gradle`, build logic, or plugins for:
- `afterEvaluate` / `beforeEvaluate` / `projectsEvaluated`.
- `evaluationDependsOn` / `evaluationDependsOnChildren`.
- `rootProject.ext`/`version`, `project(':x').tasks`/`configurations`/`extensions`.
- `subprojects`/`allprojects` blocks.
- `getByName`, `TaskProvider.get`, `tasks.create`.
- Hardcoded `../other/build/...` file paths.
- Task actions accessing project or global Gradle state.

This list is for **review**—do not automatically flag every occurrence as an error without inspecting context.

### Step 3 — Extract shared conventions

Create `build-logic` convention plugins for:
- Java toolchain and compiler flags.
- Testing and quality checks.
- Publishing and release policies.
- Module-specific custom tasks.

Have each subproject apply plugins matching its role. Remove root injection after confirming no module loses required configuration.

### Step 4 — Decouple cross-project data flows

For each line reading another project's state:
- Java API/bytecode → **`implementation project(':producer')`**.
- Schema/generated files → **outgoing variant/artifact**.
- Shared settings → **`Gradle property`/`Provider`** on the target.
- Lifecycle fan-out → **task path string** or aggregation plugin.
- Plugin ordering → **`pluginManager.withPlugin`**.

### Step 5 — Remove `afterEvaluate` and eager APIs

Replace:
- `afterEvaluate` with lazy task configuration/plugin callbacks.
- `tasks.create` with `tasks.register`.
- `tasks.getByName` with `tasks.named`.
- Eager `withType` closures with `configureEach`.
- `evaluationDependsOn` with dependency/variant relationships.

### Step 6 — Test across execution modes

~~~bash
./gradlew :app:run --console=plain
./gradlew :app:run --configuration-cache --console=plain
./gradlew :app:run --isolated-projects --console=plain
./gradlew :app:run --parallel --console=plain
~~~

Inspect any reported violations; do not assume one passing mode means all optimization modes pass. If an external plugin does not yet support incubating Isolated Projects, document the compatibility gap and track it via upstream/upgrade roadmaps.

### Step 7 — Verify correctness before performance

- Is Java app stdout still identical?
- Are artifacts and metadata/variants complete?
- Did tests run as expected rather than only showing `UP-TO-DATE`/`FROM-CACHE`?
- Are task input/output dependencies still accurate?
- Does it pass in a clean CI workspace?
- Are there any parallel race conditions or shared output folders?
- Were any eager task realizations or configuration-time regressions introduced?

**Never optimize by deleting task dependencies or replacing them with implicit ordering.** A fast build that produces stale outputs is a broken build.

## 15. Troubleshooting by Symptom

### Error 1 — `Project ':app' cannot access Project.version on another project ':'`

**Cause:** `:app` reads `rootProject.version`, mutable state of another project, with Isolated Projects enabled.

**Fix:** Move version into a Gradle property and set it on the current project via a convention plugin; do not use `evaluationDependsOn(':')` to dodge the error.

### Error 2 — `Cannot access Project.tasks on another project`

**Cause:** `:app` accesses `project(':core').tasks`, or root accesses child tasks.

**Fix:** Use `implementation project(':core')` to consume Java components; outgoing variants to pass artifacts; task path strings for lifecycle aggregators.

### Error 3 — `Task named compileJava not found`

**Cause:** The Java Plugin has not been applied in that project, the task name differs, or logic was placed in the wrong project.

**Fix:** Apply the right plugin, use `pluginManager.withPlugin('java')` and `tasks.named` inside that project; check `:project:tasks --all`. Do not blindly wrap in `afterEvaluate`.

### Error 4 — `Cannot call Project.afterEvaluate because project already evaluated`

**Cause:** Callback registered too late, commonly inside a lazy task configuration action.

**Fix:** Migrate logic to `Provider`/`TaskProvider`/plugin callbacks; never eagerly realize all tasks to work around lifecycle timing.

### Error 5 — `project(':core').version` differs from expected after migration

**Cause:** `Project.version` of `:core` is now set only within that project/convention; `root.version` is no longer read directly.

**Fix:** Have each project read a shared `releaseVersion` Gradle property or follow a clearly owned versioning rule, avoiding `rootProject.version` access.

### Error 6 — App does not pick up core's new implementation

**Possible causes:** Runtime classpath uses an old published JAR, duplicate class names, or dependency is not `project(':core')`.

**Fix:** Inspect `:app:dependencies --configuration runtimeClasspath`, selected variants, and actual classes/JARs. Do not patch with `evaluationDependsOn`.

### Error 7 — `--parallel` causes missing generated file errors

**Cause:** Consumer task reads producer output via a hardcoded path without a declared data dependency, or tasks write to the same output directory.

**Fix:** Producer declares output properties, consumer resolves artifacts/providers; each task owns distinct outputs so Gradle tracks the dependency graph.

### Error 8 — `Copy` task depends on `:core:apiGuideZip` yet misses the artifact

**Cause:** Only a path `dependsOn` was added, while the file path is wrong or outside the real producer output.

**Fix:** Expose the ZIP via a consumable variant and resolve via a configuration; never hardcode `../core/build/guides` paths in the consumer.

### Error 9 — `No matching variant of project ':core' was found`

**Cause:** Consumer requests attribute `api-guide-zip`, but producer has not exposed a matching configuration, the configuration is not consumable, or attribute names/types differ.

**Fix:** Inspect `:core:outgoingVariants` and `:app:resolvableConfigurations`; check artifacts, `LibraryElements` attributes, producer/consumer roles, and the project dependency.

### Error 10 — `build-logic` plugin ID not found

**Cause:** Missing `pluginManagement.includeBuild('build-logic')`, missing `groovy-gradle-plugin`, wrong file path outside `src/main/groovy`, or mismatched ID.

**Fix:** Check the four settings/`build-logic`/convention files and subproject `plugins` blocks; do not add unrelated Maven repositories looking for a local plugin.

### Error 11 — Running only `:app:compileJava` still configures many projects

**Cause:** Multi-project builds and the active Gradle mode may configure multiple projects. Isolated Projects in Gradle 9.9 still configures all projects.

**Fix:** Measure configuration overhead, modularize shared logic, and reduce eager operations; do not assume Configuration on Demand runs while Isolated Projects is enabled.

### Error 12 — Configuration Cache fails despite zero cross-project `Project` accesses

**Cause:** A task action captures `Project`/`Gradle`/`Settings` references or unsupported state, which is distinct from cross-project mutable access.

**Fix:** Use custom task types with managed inputs/outputs and injected services; check the Configuration Cache report.

### Error 13 — `:core:jar` does not run during app compilation

**Explanation:** Gradle can use the classes output variant instead of a JAR for Java compilation. This is usually a normal optimization.

**Action:** Inspect `:core:outgoingVariants` and `:app:compileClasspath`; do not add `dependsOn(':core:jar')` just to make logs match expectations.

### Error 14 — Root `subprojects {}` applies plugins to modules that do not need Java

**Cause:** Root injects shared configuration into every child regardless of role.

**Fix:** Create role-based convention plugins and have each child opt in.

### Error 15 — `mustRunAfter` does not make the other task execute

**Cause:** Ordering rules do not create task dependencies.

**Fix:** Use `dependsOn` when a lifecycle task is needed, or a dependency/variant when consuming task outputs.

### Error 16 — `TaskProvider.get()` slows down configuration

**Cause:** Tasks are realized unnecessarily; `getByName`, `tasks.all`, and eager `withType` closures can cascade.

**Fix:** Use `tasks.register`, `tasks.named`, and `configureEach`; keep `Provider`s lazy until a task actually consumes the value.

### Error 17 — `afterEvaluate` sets toolchain, yet another plugin overrides it

**Cause:** Multiple callbacks/plugins mutate the same property in non-obvious order; `afterEvaluate` does not guarantee global precedence.

**Fix:** Establish ownership via convention/plugin APIs, use `.convention(...)` instead of competing assignments, and configure within the plugin's proper lifecycle.

### Error 18 — Changing `include` order changes build results

**Cause:** The build relies on evaluation/injection ordering or global mutable state.

**Fix:** Audit cross-project references, replace with explicit dependencies and plugin conventions, and test across multiple modes to surface implicit ordering.

### Error 19 — Gradle property is not read inside the included build

**Cause:** An included build has its own settings/Gradle property context. The value is being read at the wrong time or on the wrong object.

**Fix:** Inside a convention plugin **applied to a target project**, use the target's `providers.gradleProperty`; for configuring `build-logic`/`settings.gradle` itself, supply inputs to the included build explicitly if needed.

### Error 20 — `--dry-run` shows the task graph but produces no Java stdout

**Cause:** `--dry-run` does not execute tasks.

**Fix:** Run `:app:run` for real and verify stdout; also read `UP-TO-DATE`/`FROM-CACHE`/executed outcomes carefully.

## 16. Multi-Project Build Review Checklist

1. Are project owners and public artifacts/variants clearly defined?
2. Does `settings.gradle` include only genuinely needed projects and included builds?
3. Does each module apply the right plugins for its role?
4. Are convention plugins used for Java toolchain/quality/build policies?
5. Does any code in `:app` read `rootProject.version`/`ext` or `:core.tasks`?
6. Are there `subprojects`/`allprojects` blocks solely injecting task/plugin config?
7. Is `afterEvaluate` used merely to wait for plugins/tasks to appear?
8. Is `evaluationDependsOn` used merely to read another project's property or artifact?
9. Do cross-project Java APIs use `implementation`/`api` project dependencies?
10. Does custom file sharing use outgoing variants and attributes?
11. Do consumers avoid hardcoding producer `build/` paths?
12. Do producer tasks declare outputs and consumer tasks declare inputs?
13. Are `TaskProvider`s kept lazy without unnecessary eager `.get()` calls?
14. Does `tasks.withType` use `configureEach` instead of eager closures?
15. Do `withPlugin`/`withId` attach callbacks to the plugin lifecycle of the right project?
16. Does task lifecycle orchestration use task paths rather than reading task objects cross-project?
17. Are shared versions/settings read by each project from Gradle properties/`Provider`s?
18. Do task actions avoid capturing `Project` references for Configuration Cache?
19. Have `outgoingVariants`/`resolvableConfigurations`/`compileClasspath` been inspected?
20. Have `--configuration-cache`, `--isolated-projects` (if supported), and `--parallel` been tested to uncover issues?
21. Were test/CI gates and Java outputs verified after migration?
22. Is there documentation explaining ownership and data flows between projects?

## 17. Practice Exercises

**Exercise 1.** Does `afterEvaluate` run after the project is evaluated or after all tasks have executed? Does it automatically wait for all subprojects to finish?

**Exercise 2.** In `:app`, does `implementation project(':core')` count as directly reading `:core.tasks`?

**Exercise 3.** Why is calling `project(':core').tasks.named('jar').get()` dangerous under Isolated Projects?

**Exercise 4.** Which API should configure UTF-8 for every `JavaCompile` task in a project instead of `afterEvaluate`?

**Exercise 5.** Does `tasks.register` create a `TaskProvider` or immediately execute `doLast`?

**Exercise 6.** Why is root `subprojects { apply plugin: 'java' }` less transparent than a convention plugin applied by each module itself?

**Exercise 7.** App needs a Java API from core; is `dependsOn(':core:jar')` needed?

**Exercise 8.** App needs a ZIP output from core without reading `core.tasks`. What producer and consumer steps are involved?

**Exercise 9.** Does `evaluationDependsOn(':core')` replace the dependency between `core:compileJava` and `app:compileJava`?

**Exercise 10.** Do `rootProject.version` and `rootProject.path` follow the same rules under Isolated Projects?

**Exercise 11.** How does `pluginManager.withPlugin('java')` differ from `apply plugin: 'java'`?

**Exercise 12.** Are Configuration Cache and Isolated Projects the same feature?

**Exercise 13.** Does Isolated Projects in Gradle 9.9 automatically skip configuring projects not in the task graph?

**Exercise 14.** Is `dependsOn(':core:check')` allowed in Isolated Projects, and when is it insufficient?

**Exercise 15.** Why does `mustRunAfter` not guarantee the producer task actually runs?

**Exercise 16.** If app must copy artifact `api-guide.zip`, why are an outgoing variant and a resolvable configuration needed?

**Exercise 17.** Which roles do `canBeConsumed`, `canBeResolved`, and `dependencyScope` correspond to?

**Exercise 18.** If consumer requests `LibraryElements=api-guide-zip` while producer exposes only a JAR, what is the expected outcome?

**Exercise 19.** Why does calling `TaskProvider.get()` too early defeat configuration avoidance?

**Exercise 20.** When version sits in `gradle.properties` of the main build, which API can a convention plugin applied to app use without touching `rootProject.version`?

**Exercise 21.** If a task's `doLast` uses `project.version` and Configuration Cache reports an error, how should a custom task type be designed?

**Exercise 22.** Name the three most important migration steps when a build has `afterEvaluate`/`evaluationDependsOn` and root `subprojects` configuration.

### Suggested answers

1. **After that project's evaluation**, during the configuration phase; it waits for neither all subprojects nor task execution.
2. **No.** It is Gradle's official project dependency declaration.
3. It accesses another project's mutable `tasks` container, and `.get()` also eagerly realizes the task.
4. **`tasks.withType(JavaCompile).configureEach`**, placed in the project or convention plugin.
5. `register` returns a **`TaskProvider`**; `doLast` runs only in the execution phase when the task actually executes.
6. Root injection hides configuration and introduces coupling; conventions express ownership and opt-in explicitly.
7. **No.** `implementation project(':core')` lets Gradle pick the proper variant and producer outputs.
8. Core defines a `TaskProvider` artifact and consumable variant; app declares a dependency + resolvable configuration requesting matching attributes, then `Copy.from(FileCollection)`.
9. **No.** `evaluationDependsOn` affects only evaluation order.
10. **No.** `version` is mutable; `path` is immutable identity and generally allowed.
11. `withPlugin` reacts when a plugin is applied; `apply plugin` actively applies it.
12. **No.** Configuration Cache caches configuration/task graphs; Isolated Projects restricts cross-project mutable state and enables parallel config.
13. **No in Gradle 9.9**; all projects are still configured and Configuration on Demand is ignored.
14. **Yes**, to schedule a lifecycle task by path; insufficient when you actually need data artifacts.
15. `mustRunAfter` only orders tasks **if both are already in the graph**; it creates no dependency.
16. The artifact contract lets Gradle select and produce the right ZIP without hardcoded paths or cross-project state access.
17. Producer exposes via `consumable`; consumer resolves via `resolvable`; dependencies are declared via `dependencyScope` when using role-based factories.
18. Variant resolution **finds no compatible artifact** (typically failing with an error) rather than picking an unrelated JAR.
19. `.get()` forces task realization, increasing unnecessary configuration work.
20. **`providers.gradleProperty('releaseVersion')`** on the target project.
21. Managed task `@Input Property<String>`, configured from a `Provider` during configuration, with `@TaskAction` using only `property.get()` and `Logger`.
22. Record baseline, replace root injection with convention plugins, replace cross-project state accesses with project dependencies/outgoing variants, and test across configuration modes.

## Official Reference Documentation

- [Gradle User Manual — Build Lifecycle](https://docs.gradle.org/current/userguide/build_lifecycle.html): initialization, configuration, execution, and `afterEvaluate`.
- [Gradle User Manual — Multi-Project Builds](https://docs.gradle.org/current/userguide/multi_project_builds.html): project structure and the task/project dependency model.
- [Gradle User Manual — Task Configuration Avoidance](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html): `tasks.register`, `tasks.named`, `configureEach`, and `afterEvaluate` pitfalls.
- [Gradle User Manual — Isolated Projects](https://docs.gradle.org/current/userguide/isolated_projects.html): mutable `Project` state constraints, task path exceptions, and Gradle 9.9 limitations.
- [Gradle User Manual — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): configuration state reuse.
- [Gradle User Manual — Configuration Cache Requirements](https://docs.gradle.org/current/userguide/configuration_cache_requirements.html): task state and captured `Project` references.
- [Gradle User Manual — Best Practices for Structuring Builds](https://docs.gradle.org/current/userguide/best_practices_structuring_builds.html): included build `build-logic` and convention plugin guidance.
- [Gradle User Manual — Sharing Build Logic Between Subprojects](https://docs.gradle.org/current/userguide/sharing_build_logic_between_subprojects.html): why to avoid `allprojects`/`subprojects` injection.
- [Gradle User Manual — Convention Plugins](https://docs.gradle.org/current/userguide/implementing_gradle_plugins_convention.html): per-module precompiled script plugins.
- [Gradle User Manual — Groovy Gradle Plugin](https://docs.gradle.org/current/userguide/groovy_gradle_plugin.html): authoring Groovy DSL convention plugins.
- [Gradle User Manual — How to Share Outputs Between Projects](https://docs.gradle.org/current/userguide/how_to_share_outputs_between_projects.html): producer/consumer configurations, variant-aware artifacts.
- [Gradle User Manual — Variant-Aware Resolution](https://docs.gradle.org/current/userguide/variant_aware_resolution.html): matching attributes and `outgoingVariants` diagnostics.
- [Gradle User Manual — Creating Dependency Configurations](https://docs.gradle.org/current/userguide/declaring_configurations.html): `consumable`/`dependencyScope`/`resolvable` roles.
- [Gradle User Manual — Configuration on Demand](https://docs.gradle.org/current/userguide/configuration_on_demand.html): decoupled projects and limitations.
- [Gradle API — Project](https://docs.gradle.org/current/javadoc/org/gradle/api/Project.html): `afterEvaluate` and `evaluationDependsOn` semantics.

**Remember:** **`afterEvaluate`** only signals that a project has finished evaluating; it does not resolve producer/consumer dependencies. **`evaluationDependsOn`** only forces evaluation ordering; it does not legitimize cross-project mutable state access. **Root `allprojects`/`subprojects` injection** should be replaced by **convention plugins** applied by each module itself. When consuming another module's API, declare a **project dependency**; when needing a custom file, publish an **outgoing variant** and resolve it in the consumer. `TaskProvider`/`Provider` keep configuration lazy; Isolated Projects helps detect state coupling. Verify the task graph, dependency variants, Java runtime outputs, and optimization modes after migration.