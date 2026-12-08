# Migrating Build Scripts from Groovy DSL to Kotlin DSL in Gradle

## 1. Objectives and What Actually Changes

Gradle supports **Groovy DSL** (`build.gradle`, `settings.gradle` files) and **Kotlin DSL** (`build.gradle.kts`, `settings.gradle.kts` files). Moving from Groovy to Kotlin changes the **build script language** and how Gradle APIs are invoked. Project, Plugin, Task, Configuration, Dependency, Provider, and build lifecycle concepts remain the same Gradle concepts as before.

**Do not confuse three distinct activities:**

- **Changing DSL:** changing Gradle's configuration syntax and filenames, such as `dependencies { implementation 'g:a:v' }` into `dependencies { implementation("g:a:v") }`.
- **Upgrading Gradle/plugins:** changing the Gradle Wrapper, Java toolchain, or plugin versions; this can alter behavior and should be tested separately.
- **Changing application language:** replacing Java code with Kotlin or vice versa. Migrating the DSL **does not require** converting application code or installing the Kotlin JVM plugin for a pure Java project.

A migration succeeds when projects and plugins are configured properly, dependencies resolve equivalently, key tasks still exist, builds and tests pass, required artifacts remain unchanged unexpectedly, and pipelines/IDEs reference the new filenames.

## 2. File Inventory, Migration Order, and Establishing a Baseline

| Purpose | Groovy DSL Name | Kotlin DSL Name |
| --- | --- | --- |
| Build settings | `settings.gradle` | `settings.gradle.kts` |
| Root project | `build.gradle` | `build.gradle.kts` |
| Subproject | `app/build.gradle` | `app/build.gradle.kts` |
| Applied configuration script | `gradle/quality.gradle` | `gradle/quality.gradle.kts` |
| Init script (if used) | `init.gradle` | `init.gradle.kts` |

Gradle allows **different projects to use both DSLs within the same multi-project build**. You can migrate file by file or module by module without having to convert everything in a single commit. Within a single project directory, keep only **one active build script** recognized by Gradle as the configuration source; rely on version control to preserve the old version. When renaming scripts applied from elsewhere, update the callers' paths.

Before migrating, on a revertible branch, record current inputs and baseline results:

```bash
./gradlew --version
./gradlew projects
./gradlew tasks --all
./gradlew build
```

For larger projects, also run key module tasks such as `:app:build`, `:app:test`, `:app:run`, `:service:bootJar`, or publish/codegen tasks if they actually exist. Save artifact names, dependency graphs, test reports, and project paths. Do not treat "the script compiles" as sufficient proof that all behavior was preserved.

**Safe migration strategy:** clean up Groovy syntax first; migrate `settings.gradle` and each `build.gradle` in small increments; re-run the Gradle Wrapper after every change; handle dynamic Groovy plugins, CI, and build-logic refactoring last. Avoid mixing DSL migration with unrelated plugin/Gradle upgrades, since errors become hard to isolate.

## 3. Groovy and Kotlin Syntax Differences to Know

Groovy allows omitting parentheses on method calls and supports dynamic typing. Kotlin checks types at script compilation time, distinguishes strings from characters, uses `val`/`var` instead of `def`, and requires explicit function calls.

| Element | Groovy DSL | Kotlin DSL |
| --- | --- | --- |
| Strings | `'java'` or `"java"` | `"java"`; `'j'` is of type `Char` |
| Method calls | `id 'java'` | `id("java")` |
| Property assignment | `group = 'com.acme'` | `group = "com.acme"` |
| Local variables | `def mode = 'dev'` | `val mode = "dev"` or `var mode = "dev"` |
| Lists | `['dev', 'prod']` | `listOf("dev", "prod")` |
| Maps | `[dev: 1, prod: 3]` | `mapOf("dev" to 1, "prod" to 3)` |
| Printing output | `println 'Hello'` | `println("Hello")` |
| String with variable | `"mode=${mode}"` | `"mode=$mode"` or `"mode=${mode}"` |
| Extra properties | `ext.channel = 'beta'` | `extra["channel"] = "beta"` |
| Task registration | `tasks.register('hello') { }` | `tasks.register("hello") { }` |
| Applying scripts | `apply from: 'quality.gradle'` | `apply(from = "quality.gradle")` |

**Distinguish assignment from method calls:** `group = "com.acme"` assigns the `group` property on `Project`; `implementation("g:a:v")` is a dependency API call. Adding `()` to every Groovy line causes errors when a line is actually a property. Conversely, turning `implementation '...'` into `implementation = "..."` is also wrong.

For conditionals, Groovy truth differs from Kotlin:

```groovy
def targets = []
if (!targets) {
    println 'No targets'
}
```

```kotlin
val targets = emptyList<String>()
if (targets.isEmpty()) {
    println("No targets")
}
```

Groovy treats empty lists, `0`, empty strings, etc. as false in conditions; Kotlin requires an explicit `Boolean`. The Elvis operator `?:` also differs: in Groovy it triggers the fallback on "falsy" values, whereas in Kotlin it only triggers on `null`. If configuration assigns specific meaning to `0` or `false`, translate according to the **intended semantics**.

## 4. Settings: Migrating Project Name and Multi-Project Structure

**Before – `settings.gradle`:**

```groovy
rootProject.name = 'migration-lab'
include 'core', 'app'
```

**After – `settings.gradle.kts`:**

```kotlin
rootProject.name = "migration-lab"
include(":core", ":app")
```

`rootProject.name` and `include` belong to the **`Settings`** API, distinct from `Project` in `build.gradle.kts`. `:core` and `:app` are logical project paths, not Java packages or class names.

If the build uses `pluginManagement`:

```groovy
pluginManagement {
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}
```

then Kotlin DSL can keep it nearly verbatim:

```kotlin
pluginManagement {
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}
```

The `pluginManagement.repositories` block finds **plugins**, whereas project `repositories` or `dependencyResolutionManagement.repositories` in settings (if configured) resolves **module dependencies**. Converting syntax is not an occasion to arbitrarily change repository sources, policies, dependency catalogs, or dependency resolution behavior.

## 5. Plugins: Updating Syntax and Understanding Accessor Generation Timing

**Groovy:**

```groovy
plugins {
    id 'java-library'
    id 'maven-publish'
    id 'com.example.demo-plugin' version '1.0.0' apply false
}
```

**Kotlin:**

```kotlin
plugins {
    id("java-library")
    id("maven-publish")
    id("com.example.demo-plugin") version "1.0.0" apply false
}
```

The `com.example.demo-plugin` plugin is a syntax illustration and is not guaranteed to exist on plugin repositories. For Gradle core plugins, Kotlin DSL also provides plugin accessor syntax when appropriate. During migration, the `id("java-library")` form is usually easiest to cross-check against the Groovy source.

**Legacy Groovy style:**

```groovy
apply plugin: 'java'
```

Kotlin equivalent: `apply(plugin = "java")`. However, **you should use the `plugins { id("java") }` block whenever possible**. Kotlin DSL generates many *type-safe model accessors* based on plugins/models present before evaluating the script body. If a plugin is applied late in the script body via `apply(plugin = ...)`, calls like `implementation("...")` or `java { ... }` may lack generated accessors to compile.

When late application is unavoidable, use explicit APIs by **name or type** (see Section 10); do not add `afterEvaluate` as a blanket trick to mask errors. Community plugins may have specific Kotlin DSL caveats; consult the documentation for that exact plugin version.

## 6. Repositories and Dependencies: Calling the Right APIs

### Repositories

**Groovy:**

```groovy
repositories {
    mavenCentral()
    maven {
        url 'https://repo.example.org/releases'
    }
}
```

**Kotlin:**

```kotlin
repositories {
    mavenCentral()
    maven {
        url = uri("https://repo.example.org/releases")
    }
}
```

`mavenCentral()` is a zero-argument method; `url` is a property accepting a URI, so `url = uri("...")` is clear. The URL above only illustrates syntax; a real build needs a working repository, access permissions, and matching artifacts.

### External Module Dependencies and In-Build Project Dependencies

**Groovy (Java plugin applied):**

```groovy
dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'
    implementation project(':core')
    testImplementation files('libs/test-utils.jar')
}
```

**Kotlin:**

```kotlin
dependencies {
    implementation("org.apache.commons:commons-lang3:3.17.0")
    implementation(project(":core"))
    testImplementation(files("libs/test-utils.jar"))
}
```

`implementation` and `testImplementation` are configuration APIs created by plugins; they are not global Kotlin keywords. `project(":core")` only exists if settings declares that project. The file `libs/test-utils.jar` is a sample input; running requires that file to exist. External Maven Central module dependencies require declaring a repository and verifying version validity.

If the build uses a version catalog `gradle/libs.versions.toml`:

```groovy
dependencies {
    implementation libs.guava
}
```

translates to:

```kotlin
dependencies {
    implementation(libs.guava)
}
```

Only use `libs.guava` if the catalog actually defines that alias. Do not invent libraries or alter versions just because the build script language changed.

### Excluding Dependencies

**Groovy:**

```groovy
dependencies {
    implementation('com.example:feature:1.0') {
        exclude group: 'org.slf4j', module: 'slf4j-simple'
    }
}
```

**Kotlin:**

```kotlin
dependencies {
    implementation("com.example:feature:1.0") {
        exclude(group = "org.slf4j", module = "slf4j-simple")
    }
}
```

This illustrates the common `exclude` API; the dependency `com.example:feature:1.0` is not claimed to exist. For arbitrary Groovy methods taking "named arguments", do not assume they always translate to Kotlin named parameters: some methods actually accept a `Map`, in which case you must use `mapOf(...)` or the corresponding API.

## 7. Properties, Toolchains, Sources, and Plugin Extensions

**Groovy:**

```groovy
plugins {
    id 'java'
}

group = 'org.example'
version = '1.0.0'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.named('compileJava') {
    options.encoding = 'UTF-8'
}
```

**Kotlin:**

```kotlin
plugins {
    id("java")
}

group = "org.example"
version = "1.0.0"

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.named<JavaCompile>("compileJava") {
    options.encoding = "UTF-8"
}
```

`java` is an extension provided by the Java plugin; `languageVersion` is a `Property<JavaLanguageVersion>`, configurable via `set(...)`. Recent Gradle versions also support `languageVersion = JavaLanguageVersion.of(17)` for lazy property assignment; the `set` form is helpful when you want clarity around the Provider API and compatibility. `JavaCompile` is a Gradle task type; if default imports do not satisfy your project's IDE, add `import org.gradle.api.tasks.compile.JavaCompile` at the top of the script.

**Do not replace toolchain selection merely by changing the file extension.** When the build runs on JDK 21 yet the Java toolchain requires 17, the environment must have a matching JDK 17 or a configured toolchain download resolver. Gradle Wrapper version, Gradle JVM, and Java toolchain are three separate settings to distinguish.

Other plugins can create their own extension types. A Groovy block like `somePlugin { option = 'x' }` can only be migrated accurately once you know the plugin ID, extension type, and that version's API. When accessors are missing, configure by extension type or consult plugin documentation rather than guessing function names from Groovy.

## 8. Tasks: Converting Groovy Closures to Kotlin Lambdas

### Registering Tasks and Preserving Execution Phases

**Groovy:**

```groovy
tasks.register('greet') {
    group = 'learning'
    description = 'Print greeting'
    doLast {
        println 'Hello from Gradle'
    }
}
```

**Kotlin:**

```kotlin
tasks.register("greet") {
    group = "learning"
    description = "Print greeting"
    doLast {
        println("Hello from Gradle")
    }
}
```

`tasks.register` returns a `TaskProvider`, letting Gradle defer configuring unused tasks. `group` and `description` are configured when the task is realized; `doLast` is an **action** that runs during the execution phase if the task is in the graph and not skipped.

**Do not mix up these timings:**

```kotlin
println("Evaluating script")

tasks.register("example") {
    println("Configuring task")
    doLast {
        println("Running task")
    }
}
```

The first line runs when Gradle evaluates the script; the second runs only when the task is realized/configured (which can be deferred thanks to `register`); the line in `doLast` runs when the task action executes. Switching DSLs does not turn script-level code into task actions.

### Typed Tasks

**Groovy:**

```groovy
tasks.register('copyAssets', Copy) {
    from 'src/assets'
    into layout.buildDirectory.dir('assets')
}
```

**Kotlin:**

```kotlin
tasks.register<Copy>("copyAssets") {
    from("src/assets")
    into(layout.buildDirectory.dir("assets"))
}
```

`Copy` is a task type. `<Copy>` in Kotlin provides the typed API, and `layout.buildDirectory` returns a compatible Provider/Directory. This is a declarative example; actually copying files requires the `src/assets` directory to exist and the task to be invoked. Avoid `tasks.create` when you want lazy configuration and registration.

### Configuring Plugin-Created Tasks

**Groovy:**

```groovy
tasks.named('test', Test) {
    useJUnitPlatform()
}
```

**Kotlin:**

```kotlin
import org.gradle.api.tasks.testing.Test

plugins {
    id("java")
}

tasks.named<Test>("test") {
    useJUnitPlatform()
}
```

Task-specific methods like `useJUnitPlatform()` require the exact `Test` type. If you call `tasks.named("test")` and Gradle/Kotlin only knows the general `Task` type, the compiler may report `Unresolved reference: useJUnitPlatform`. You can use the `tasks.test { useJUnitPlatform() }` accessor when the plugin has been applied and the accessor is available.

### Task Dependencies Must Still Be Preserved

**Groovy:**

```groovy
def prepare = tasks.register('prepare') {
    doLast { println 'prepare' }
}

tasks.register('executeDemo') {
    dependsOn prepare
    doLast { println 'executeDemo' }
}
```

**Kotlin:**

```kotlin
val prepare = tasks.register("prepare") {
    doLast { println("prepare") }
}

tasks.register("executeDemo") {
    dependsOn(prepare)
    doLast { println("executeDemo") }
}
```

Running `./gradlew -q executeDemo` prints from these two actions:

```text
prepare
executeDemo
```

`dependsOn` wires the task graph; it does not replace `implementation(project(":core"))`, which declares software/classpath dependencies. `mustRunAfter` and `shouldRunAfter` establish ordering when tasks are both selected, and do not pull another task into the graph on their own.

## 9. Providers, Local Variables, and Extra Properties

### Local Variables

`def channel = 'dev'` in Groovy usually converts to `val channel = "dev"` in Kotlin; use `var` if the variable must be reassigned. Lists and maps convert to `listOf`, `mapOf`, or mutable collections when needed. A `val` holding a `MutableList` does not make the list itself immutable.

### Extra Properties

**Groovy:**

```groovy
ext.releaseChannel = 'beta'
println project.ext.releaseChannel
```

**Kotlin:**

```kotlin
extra["releaseChannel"] = "beta"
println(extra["releaseChannel"] as String)
```

`ext` and `extra` are Gradle APIs on objects supporting extra properties; they are not local variables. In multi-project builds, watch whether a property belongs to the root project or a subproject. Do not convert reads of `rootProject.ext` into subproject `extra` and assume they are equivalent. For widely shared configuration, consider convention plugins or typed configuration in a separate refactor pass.

### Project Properties and Providers

**Groovy:**

```groovy
def stageProvider = providers.gradleProperty('stage').orElse('dev')
tasks.register('showStage') {
    doLast {
        println "stage=${stageProvider.get()}"
    }
}
```

**Kotlin:**

```kotlin
val stageProvider = providers.gradleProperty("stage").orElse("dev")
tasks.register("showStage") {
    doLast {
        println("stage=${stageProvider.get()}")
    }
}
```

`./gradlew -q showStage` prints `stage=dev`. `./gradlew -q showStage -Pstage=prod` prints `stage=prod`. `Provider<String>` is Gradle's API for deferred values; it is not a regular Groovy/Kotlin string. Use `map`, `flatMap`, and `set`/assignment into Gradle properties where supported, avoiding calling `get()` during configuration merely for convenience.

## 10. Complete Runnable Migration: :core and :app

The exercise has a Java library `:core` and an application `:app`; the project dependency remains intact after migration. Only a compatible Gradle Wrapper and JDK 17 for the Java toolchain (or a configured toolchain resolver) are needed, with no external dependencies to download.

### Structure

```text
migration-lab/
├── settings.gradle               # Before migration
├── core/
│   ├── build.gradle              # Before migration
│   └── src/main/java/demo/core/Greeting.java
└── app/
    ├── build.gradle              # Before migration
    └── src/main/java/demo/app/Main.java
```

When migrating, replace each `*.gradle` file with its corresponding `*.gradle.kts` file. Do not leave two parallel configuration scripts in the same project as two active files. A root `build.gradle` is not strictly required: the root `Project` still exists via settings. If you need to generate a Wrapper for a new exercise and Gradle is installed locally, run `gradle wrapper` at the root; real projects should use their existing Wrapper.

### Three Groovy Scripts Before Migration

**`settings.gradle`:**

```groovy
rootProject.name = 'migration-lab'
include 'core', 'app'
```

**`core/build.gradle`:**

```groovy
plugins {
    id 'java-library'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
```

**`app/build.gradle`:**

```groovy
plugins {
    id 'application'
}

application {
    mainClass = 'demo.app.Main'
}

dependencies {
    implementation project(':core')
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

def environment = providers.gradleProperty('environment').orElse('dev')

tasks.register('showEnvironment') {
    group = 'learning'
    doLast {
        println "environment=${environment.get()}"
    }
}
```

### Three Kotlin Scripts After Migration

**`settings.gradle.kts`:**

```kotlin
rootProject.name = "migration-lab"
include(":core", ":app")
```

**`core/build.gradle.kts`:**

```kotlin
plugins {
    id("java-library")
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}
```

**`app/build.gradle.kts`:**

```kotlin
plugins {
    id("application")
}

application {
    mainClass.set("demo.app.Main")
}

dependencies {
    implementation(project(":core"))
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

val environment = providers.gradleProperty("environment").orElse("dev")

tasks.register("showEnvironment") {
    group = "learning"
    doLast {
        println("environment=${environment.get()}")
    }
}
```

### Two Java Files Requiring No Changes

**`core/src/main/java/demo/core/Greeting.java`:**

```java
package demo.core;

public final class Greeting {
    private Greeting() {
    }

    public static String message() {
        return "Hello from core";
    }
}
```

**`app/src/main/java/demo/app/Main.java`:**

```java
package demo.app;

import demo.core.Greeting;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println("Application: " + Greeting.message());
    }
}
```

To verify the Java sources independently of Gradle, from the root on macOS/Linux:

```bash
mkdir -p out
javac -d out core/src/main/java/demo/core/Greeting.java app/src/main/java/demo/app/Main.java
java -cp out demo.app.Main
```

`javac -d out` writes `.class` files by package under `out`, and `java -cp out` executes the main class. On Windows, replace `mkdir -p out` with `mkdir out` if the directory does not exist yet; the remaining `javac`/`java` commands are identical.

**Exact stdout printed by Java:**

```text
Application: Hello from core
```

### Running Gradle Before and After Migration

```bash
./gradlew projects
./gradlew :app:tasks --all
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew :app:run
./gradlew :app:build
./gradlew -q :app:showEnvironment
./gradlew -q :app:showEnvironment -Penvironment=prod
```

On Windows, use `gradlew.bat` instead of `./gradlew`. The program from `:app:run` prints `Application: Hello from core`. The two `showEnvironment` runs print respectively:

```text
environment=dev
```

```text
environment=prod
```

**Why are both DSLs equivalent in this example?** Both settings declare the same two Projects; `:core` applies `java-library`; `:app` applies `application` and has dependency `implementation(project(":core"))`; Java toolchain is 17; main class is `demo.app.Main`; and task `showEnvironment` reads the same property and prints the same values. Gradle may print different status logs or task states due to caching/build state, yet essential program behavior and dependency graphs must match.

## 11. Type-Safe Accessors: When Are They Present and When Not?

One benefit of Kotlin DSL is that Gradle generates typed accessors for many model elements (configurations, extensions, tasks, source sets) **created when the schema is shaped before executing the script body**. Typically, plugins in the `plugins { }` block provide these elements.

The following example **has** the `implementation(...)` accessor thanks to the Java plugin:

```kotlin
plugins {
    id("java")
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.17.0")
}
```

When applying a plugin late, string-based APIs may be needed:

```kotlin
apply(plugin = "java")

dependencies {
    add("implementation", "org.apache.commons:commons-lang3:3.17.0")
}
```

Similarly, when creating a custom configuration in the script body:

```kotlin
val tooling by configurations.creating

dependencies {
    add("tooling", "org.apache.commons:commons-lang3:3.17.0")
}
```

`tooling("...")` is unlikely to have a type-safe accessor, since that configuration was created after the point where Gradle generates accessors. The snippet above shows declaration syntax; a real custom configuration also needs proper resolvable/consumable roles and wiring into an appropriate task.

To configure the Java extension after late application, use the extension type:

```kotlin
import org.gradle.api.plugins.JavaPluginExtension

apply(plugin = "java")

configure<JavaPluginExtension> {
    sourceCompatibility = JavaVersion.VERSION_17
}
```

If accessors for another plugin are missing, look up its actual extension class in the plugin docs and configure via `configure<ActualExtension>`. For tasks with specialized APIs, use `tasks.named<Test>("test")` instead of `tasks.named("test")` when calling `Test`-specific APIs. Running `./gradlew :app:kotlinDslAccessorsReport` can inspect the accessors Gradle generated for project `:app` when the task exists.

## 12. Dynamic Groovy-Dependent Plugins and Multi-Script Environments

Some Groovy-authored plugins accept `groovy.lang.Closure`, use named map arguments, or rely on dynamic methods/properties. Kotlin DSL does not automatically convert every dynamic Groovy expression into typed Kotlin. Options:

1. Use the official Kotlin DSL syntax for **that exact plugin version**, if available.
2. Use `Action<T>`-based plugin APIs or typed extensions; Kotlin lambdas normally interoperate directly with these APIs.
3. If a plugin strictly requires a Groovy Closure, Kotlin DSL offers helpers such as `closureOf<T>`, `delegateClosureOf<T>`, and `withGroovyBuilder`. Apply only after confirming the actual method/delegate, as no single adapter works universally for every plugin.
4. Temporarily keep a separate Groovy script for highly dynamic configuration, applying it via `apply(from = "legacy-config.gradle")` from the Kotlin script, and migrate incrementally once supported by the plugin.

Example applying a Groovy script from Kotlin:

```kotlin
plugins {
    id("java")
}

apply(from = "legacy-config.gradle")
```

This example **only runs when** `legacy-config.gradle` exists and contains valid build logic. In multi-project builds, Groovy and Kotlin child scripts can coexist; however, applying scripts/plugins after `plugins { }` does not guarantee generating type-safe accessors inside the script body being compiled.

If the Groovy build uses `allprojects { ... }`, `subprojects { ... }`, `buildSrc`, or included builds, analyze each part before changing it. Switching DSLs does not mean moving configuration from root down to modules or changing convention plugin strategies. If you do want to restructure, use a separate test pass to avoid altering semantics within the same migration.

## 13. Typical Errors and How to Fix Them

| Error/Symptom | Cause | How to Handle |
| --- | --- | --- |
| `Unexpected tokens`, `Expecting an expression` | Leftover Groovy syntax like `id 'java'`, `def`, map `[key: value]`. | Write Kotlin calls with parentheses, `val/var`, `mapOf`. |
| `Too many characters in a character literal` | Kept `'java'` as a String in Kotlin. | Change to `"java"`. |
| `Unresolved reference: implementation` | Plugin providing the configuration was not applied before accessor generation. | Use `plugins { }` with the right plugin or `add("implementation", ...)`. |
| `Unresolved reference: java` | Java extension does not exist or lacks an accessor. | Check the plugin, use `configure<JavaPluginExtension>` when needed. |
| `Unresolved reference: useJUnitPlatform` | Configuring `test` with the generic `Task` type. | Use `tasks.named<Test>("test")` / `Test` accessor. |
| `Type mismatch` for repository URL | Used `url "..."` or wrong string type. | Write `url = uri("...")`. |
| `Unresolved reference: it` | Groovy closures and Kotlin lambdas differ in receivers vs. parameters. | Check the API, use an explicit parameter or the right receiver. |
| `Property 'foo' not found` | Dynamic `def`/`ext` variables from Groovy are no longer looked up the old way. | Identify which Project/Settings/extension owns the property; use `extra`/typed APIs. |
| Task actions run differently than before | Accidentally changed `dependsOn`, task config, `doLast`, or Provider usage. | Compare task graphs and real outputs, preserving old semantics. |
| Dependencies fail to resolve | Wrong repo, project path, configuration, or version. | Compare `dependencies --configuration ...` before/after, verify repositories and plugins. |
| IDE shows errors while CLI succeeds | IDE has not reloaded the Kotlin DSL model. | Re-sync the Gradle project, use the Wrapper to confirm real errors. |
| CI still looks for `build.gradle` | Old script path references in CI or `apply(from = ...)`. | Update references and run a clean checkout. |
| Groovy plugin does not compile in Kotlin DSL | Dynamic/Closure API incompatible. | Check plugin version docs; use typed/interop APIs or keep a separate Groovy script. |

**Special example:** when Groovy writes `project.version` during configuration and later mutates the version, a string interpolated early **will not automatically update**. During migration, avoid accidentally reading Providers/properties early and changing the result. Similarly, switching `tasks.create` to `tasks.register` benefits lazy configuration, yet verify task realization order/timing if the old build relied on side effects.

## 14. Practical Migration QA Process for Real Projects

### 14.1. Verify Model and Script Compilation

```bash
./gradlew --version
./gradlew help
./gradlew projects
./gradlew tasks --all
./gradlew :app:tasks --all
```

Check project paths, existing plugins/tasks, and any unresolved references or script compilation errors. Kotlin DSL may take extra script compilation time on a clean checkout; initial timing differences alone do not prove functional changes.

### 14.2. Verify Dependencies and Task Graph

```bash
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew :app:compileJava --dry-run
./gradlew :app:build --dry-run
```

`--dry-run` shows which tasks are scheduled without executing actions and **does not prove** Java code or tests actually succeed. Compare dependencies, classpaths, toolchains, required task order, and artifact producers against the baseline.

### 14.3. Run Real Builds, Tests, and Artifacts

```bash
./gradlew :app:build
./gradlew :app:run
./gradlew -q :app:showEnvironment -Penvironment=prod
```

For projects with integration tests, publishing, code generation, signing, Docker/Android, etc., run the corresponding tasks in an allowed environment. Compare artifact names/contents, test reports, main class, manifests, compiler options, and meaningful outputs. Do not demand byte-for-byte identical logs, since caches and versions can alter status lines.

### 14.4. Verify IDE and CI

Reload the project via the Gradle Wrapper in the IDE; check type-safe accessors, imports, and Kotlin script errors. Run the pipeline on a clean checkout with the recorded JDK/Gradle versions. Search for references to `build.gradle`, `settings.gradle`, and `gradle/quality.gradle` in CI, wrapper scripts, and any `apply(from = ...)`. If a plugin requires credentials, internal services, or unavailable toolchains, explicitly document the testing limitation instead of guessing.

**Do not confuse:** a Kotlin DSL script compiling cleanly is only the first gate; `:app:build`, tests, dependency resolution, artifacts, and CI working properly are the actual proof of migration.

## 15. End-of-Lesson Quick Reference Table

| Groovy DSL | Kotlin DSL |
| --- | --- |
| `plugins { id 'java' }` | `plugins { id("java") }` |
| `id 'x.y' version '1.2'` | `id("x.y") version "1.2"` |
| `apply plugin: 'java'` | `apply(plugin = "java")`, prefer `plugins { }` |
| `implementation 'g:a:v'` | `implementation("g:a:v")` |
| `implementation project(':core')` | `implementation(project(":core"))` |
| `testImplementation files('libs/x.jar')` | `testImplementation(files("libs/x.jar"))` |
| `exclude group: 'g', module: 'm'` | `exclude(group = "g", module: "m")` in the matching DSL |
| `def opts = ['dev', 'prod']` | `val opts = listOf("dev", "prod")` |
| `def flags = [debug: true]` | `val flags = mapOf("debug" to true)` |
| `ext.branch = 'main'` | `extra["branch"] = "main"` |
| `println "Hello, $name"` | `println("Hello, $name")` |
| `tasks.register('hello') { }` | `tasks.register("hello") { }` |
| `tasks.register('copy', Copy) { }` | `tasks.register<Copy>("copy") { }` |
| `tasks.named('test', Test) { }` | `tasks.named<Test>("test") { }` |
| `dependsOn prepare` | `dependsOn(prepare)` |
| `apply from: 'rules.gradle'` | `apply(from = "rules.gradle")` |
| `include 'core', 'app'` | `include(":core", ":app")` |

How to think when encountering a line you aren't sure how to convert: **determine whether it is a Groovy expression or a Gradle API; identify the object being configured; look up the actual method/property/type; translate with typed Kotlin; and verify with the project's own Gradle Wrapper**. That is how you preserve build behavior instead of merely making the new file look like Kotlin.

### Official References

- [Gradle — Migrating build logic from Groovy to Kotlin](https://docs.gradle.org/current/userguide/migrating_from_groovy_to_kotlin_dsl.html)
- [Gradle — Kotlin DSL Primer](https://docs.gradle.org/current/userguide/kotlin_dsl.html)
- [Gradle — Multi-Project Builds](https://docs.gradle.org/current/userguide/multi_project_builds.html)
- [Gradle — Task Configuration Avoidance](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html)
- [Kotlin — Basic Syntax](https://kotlinlang.org/docs/basic-syntax.html)
