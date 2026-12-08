# Script Plugins and Their Limitations in Typing, Classpath, and Testing in Gradle

## 1. Overview: quick build logic reuse, not a fully packaged plugin

When multiple Java subprojects must all use Java 17, UTF-8 encoding, JUnit Platform, the same compiler rules, and a few utility tasks, the simplest approach is copying the same configuration snippet into multiple `build.gradle` files. However, copy-paste causes **configuration drift**: module A gets updated while module B uses the old copy; a rule can be missed; CI and developer machines are no longer consistent.

Gradle allows extracting a Groovy DSL snippet into a file such as `gradle/java-conventions.gradle` and then applying it:

~~~groovy
apply from: "$rootDir/gradle/java-conventions.gradle"
~~~

A file applied this way is called a **script plugin** or **applied script plugin**. It suits a small piece of build logic used within the same build or for quickly testing an idea. However, it is **not equivalent** to a **precompiled script plugin** or a **binary plugin** in terms of plugin identity, compile-time typing, classpath management, testing, and reusability/packaging.

This article belongs to the **Shared Build Logic** group of **Gradle Build Tool**. It focuses on the three limitations stated in the topic:

- **Typing limitations:** Groovy DSL dynamic resolution, lacking an API/plugin extension type packaged into a stable contract; Kotlin DSL applied script plugins do not receive type-safe model accessors automatically.
- **Classpath limitations:** the set of plugins/classes available to a script must come from the Gradle API, plugin/buildscript resolution, or properly scoped build logic; a Java application's dependencies do not automatically become dependencies for compiling/running build scripts.
- **Testing limitations:** a script plugin is not by default a plugin project with its own test suite/plugin-under-test classpath; it must be tested using a Gradle build fixture or migrated to a convention/binary plugin with Gradle TestKit.

Goal by the end of the article: create a runnable Java 17 example with **two modules** sharing a common `apply from:` script; understand when the script is evaluated, distinguish paths and scopes, detect classpath/type errors, write regression tests for build logic, and decide when to migrate to a precompiled convention plugin or binary plugin.

**Environment prerequisites:** a valid Gradle Wrapper, a Gradle version compatible with JDK 17, a Java 17 toolchain available or provisioned via a toolchain resolver, and Maven Central reachable if dependencies are not cached. `./gradlew` commands are for Linux/macOS; on Windows PowerShell, use `.\gradlew.bat`. Snippets labeled as excerpts only illustrate concepts and should not be treated as complete projects unless explicitly stated.

## 2. Three forms of build logic reuse

| Criterion | Script plugin `apply from:` | Precompiled script plugin | Binary plugin |
| --- | --- | --- | --- |
| Storage location | Any `.gradle` or `.gradle.kts` file in the build | `buildSrc` or included build like `build-logic/src/main/groovy`/`kotlin` | Plugin project containing Java/Kotlin/Groovy classes |
| How it is applied | `apply from: '...'` | `plugins { id 'company.java-conventions' }` | `plugins { id 'company.java-conventions' }` |
| Standalone Plugin ID | **Not** automatically created just from filename | Yes, derived from script name/package by convention | Yes, plugin ID registered via metadata |
| `plugins { }` inside file | **Not supported** | Yes, inside precompiled plugin script | Plugin class calls `pluginManager.apply` |
| Types/libraries | Script DSL/available classpath; Groovy is usually dynamic | Compiled by Gradle as a plugin; clearer build-logic classpath | Class/source compilation, declared public types/APIs |
| TestKit | Can black-box test `apply from` file via fixture | Can test plugin by ID in build-logic test fixture | Clear plugin-under-test classpath/test lifecycle |
| Publishing JAR/plugin | Not a published plugin artifact | Can be packaged, usually recommended for internal use | Suitable for publishing/sharing across builds |
| When to choose | One-off, transitional, small experiments | Internal shared conventions | Logic with types, extensions, custom tasks, long-term distribution |

**Important:** "script plugin" here refers to an **applied script** `apply from:`, distinct from a **precompiled script plugin** that has a `.gradle` extension but resides in a **plugin source set** and is compiled/registered by Gradle with an ID. A `gradle/java-conventions.gradle` file at the root **does not automatically become** plugin ID `java-conventions`.

Modern Gradle documentation views applied script plugins as suited for small utilities and quick experiments rather than a long-term foundation for complex production build logic. That does not mean every `apply from` "cannot run"; the issue is that maintainability, testing boundaries, classpath, and error detection become harder as logic grows.

## 3. How does `apply from:` work?

Consider:

~~~groovy
// app/build.gradle
plugins {
    id 'application'
}

apply from: "$rootDir/gradle/java-conventions.gradle"
~~~

Gradle evaluates the applied file as **a Gradle script attached to the target project**, here `:app`. Top-level contents of the script use the corresponding project model/context to add tasks, configure extensions, or register callbacks. It is not a Java class method call or lexical "copy/paste text"; Gradle compiles/evaluates the script and applies its configuration to the target.

### 3.1. Configuration and execution phases

Two main phases:

1. **Configuration:** Gradle evaluates build scripts and applied scripts, registering/configuring tasks via APIs. On Configuration Cache hits, configuration work may be reused instead of re-evaluated.
2. **Execution:** Gradle runs the actions of selected tasks according to the task graph.

Example applied script file:

~~~groovy
tasks.register('sayFromScript') {
    group = 'help'
    description = 'Prints a marker during task execution.'

    doLast {
        logger.quiet('script-plugin-ok')
    }
}
~~~

On the target project, `tasks.register` configures **a task provider** during the configuration phase. `logger.quiet(...)` is inside `doLast` and only runs when the task action executes. Do not print logs at the top level just to verify the build always runs: Configuration Cache may skip configuration on subsequent runs.

Command:

~~~bash
./gradlew -q :app:sayFromScript
~~~

is expected to print:

~~~text
script-plugin-ok
~~~

If the same script is applied in `:core` and `:app`, the two projects have **two separate tasks**: `:core:sayFromScript` and `:app:sayFromScript`. The shared file only describes **the same convention**, without merging the modules' task containers.

### 3.2. Script path: relative or root?

Two common syntaxes:

~~~groovy
apply from: 'gradle/java-conventions.gradle'
~~~

and:

~~~groovy
apply from: "$rootDir/gradle/java-conventions.gradle"
~~~

The first syntax uses a relative path according to script/target context resolution; in a multi-project build, calling it directly in `app/build.gradle` can easily point to an unexpected location. The second syntax explicitly points to a file under the root project, **suitable when `:core` and `:app` share one file in root/gradle**.

Do not hard-code absolute paths like `C:\Users\dev\...` or `/home/alice/...`: CI and teammates' machines will not have that path. Do not rely on the shell's current working directory as a contract; users can invoke the Wrapper from various directories.

### 3.3. Scope receiving configuration

A script applied via `apply from` in `:core` configures `:core`; it does not automatically apply to `:app`. You must apply it separately in each module or use a properly scoped convention plugin.

Example:

~~~groovy
// core/build.gradle
plugins {
    id 'java-library'
}
apply from: "$rootDir/gradle/java-conventions.gradle"
~~~

~~~groovy
// app/build.gradle
plugins {
    id 'application'
}
apply from: "$rootDir/gradle/java-conventions.gradle"
~~~

Both files consume the common script. This is better than a root `subprojects { ... }` script directly mutating every subproject's state, but as the build grows you should still migrate to a convention plugin to get full type/classpath/test tooling.

### 3.4. Plugin application order matters

If a shared script configures the `java` extension, `JavaCompile` tasks, or `Test` tasks while the project has not yet applied the Java plugin, those model elements may not exist yet.

The simple approach: the consumer build script applies `java-library`/`application` before `apply from`. For scripts used across multiple project types, you can react to the Java plugin with:

~~~groovy
pluginManager.withPlugin('java') {
    tasks.withType(JavaCompile).configureEach {
        options.encoding = 'UTF-8'
    }
}
~~~

`pluginManager.withPlugin('java')` registers an action for when the `java` plugin is applied; if the plugin is already applied, the callback can execute immediately. `tasks.withType(...).configureEach` uses configuration avoidance. This avoids forcing early realization via `tasks.getByName('compileJava')`.

For projects without the Java plugin, the callback does not configure Java compile tasks. However, if you want to **require** the module to be a Java project, apply the plugin in the consumer or fail with a clear message; do not let the policy silently skip the wrong project type.

## 4. Limitations on plugin syntax

### 4.1. Script plugins cannot use the `plugins { }` DSL

This is **invalid** inside an applied script file:

~~~groovy
// DO NOT use inside gradle/java-conventions.gradle applied via apply from:
plugins {
    id 'java-library'
}
~~~

Gradle's `plugins { }` DSL is handled specially when Gradle compiles/resolves plugins in build scripts and precompiled scripts. It is **not allowed in an applied script plugin**. Errors may indicate that the `plugins` block is only valid in appropriate script types.

Two alternative strategies:

**A. Consumer declares the plugin in `build.gradle`**, and the applied script only configures it:

~~~groovy
plugins {
    id 'java-library'
}

apply from: "$rootDir/gradle/java-conventions.gradle"
~~~

**B. For core plugins included in the Gradle distribution**, the applied script can use the legacy application method:

~~~groovy
apply plugin: 'java-library'
~~~

However, if a script plugin starts applying multiple plugins, managing third-party plugin versions, and creating extensions and custom tasks, that is a sign to switch to a **precompiled convention plugin** or **binary plugin**.

### 4.2. `apply plugin:` is not a plugin resolution declaration

For example:

~~~groovy
apply plugin: 'com.example.some-external-plugin'
~~~

does not automatically tell Gradle the external plugin implementation version or where to fetch the JAR. The plugin must **already be available on the appropriate classpath** via plugin/buildscript setup. This is a common cause of "Plugin with id ... not found" errors.

For third-party plugins, prefer declaring versions in the consumer build `plugins { id '...' version '...' }`, in plugin management policy, or in the `build-logic` dependencies of a convention plugin. Do not copy `buildscript { repositories; dependencies }` blocks into multiple applied scripts and let each script decide the version of the same plugin.

### 4.3. Precompiled script plugins are different

In a `build-logic` convention plugin:

~~~groovy
// build-logic/src/main/groovy/company.java-conventions.gradle
plugins {
    id 'java-library'
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
}
~~~

This file **is not applied via `apply from:`** in the consumer. It sits in the plugin source set compiled and registered with an ID by Gradle so consumers can use:

~~~groovy
plugins {
    id 'company.java-conventions'
}
~~~

Both snippets look like Groovy DSL syntax, but their **lifecycle, packaging, and classpath are different**. Do not move an applied script file into `build-logic/src/main/groovy` while keeping `apply from` and expecting a plugin ID as well; you need to set up the `build-logic` plugin project properly.

## 5. Limitations on types and DSL

### 5.1. Groovy dynamic resolution: convenient but prone to runtime errors

In Groovy DSL:

~~~groovy
tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
}
~~~

`JavaCompile` is a Gradle task type, and `options.encoding` is a defined property. This is relatively strongly typed even in Groovy.

But if you make a typo:

~~~groovy
// Wrong property name, to illustrate the error:
tasks.withType(JavaCompile).configureEach {
    options.encodng = 'UTF-8'
}
~~~

Groovy may not catch the error until the callback is executed during configuration, resulting in a `MissingPropertyException` or equivalent DSL error. In a large build, the error might only surface in a module that uses that task/plugin, not necessarily on every `./gradlew help`.

**How to reduce risk even before migrating:** use task types like `JavaCompile`/`Test`, `tasks.named`/`configureEach`, Gradle public APIs, and test fixtures that verify task properties. Avoid relying on undocumented dynamic methods.

### 5.2. Kotlin applied scripts lack type-safe model accessors

Kotlin DSL is known for `implementation(...)`, `java { ... }`, and `tasks.test { ... }` type-safe accessors. However, Gradle distinguishes:

- **Main build script** with `plugins { }` evaluated at the appropriate time: gets type-safe accessors for model elements from plugins applied in the `plugins` block.
- **Precompiled script plugin**: also gets type-safe model accessors per the plugin source set and Gradle rules.
- **Applied script plugin** `apply(from = "...gradle.kts")`: **does not automatically get type-safe model accessors**.

Example of using strongly typed APIs in an **applied Kotlin script** when the Java plugin has already been applied and the `JavaPluginExtension` type is available:

~~~kotlin
import org.gradle.api.plugins.JavaPluginExtension
import org.gradle.api.tasks.compile.JavaCompile

extensions.configure(JavaPluginExtension::class.java) {
    toolchain.languageVersion.set(JavaLanguageVersion.of(17))
}

tasks.withType(JavaCompile::class.java).configureEach {
    options.encoding = "UTF-8"
}
~~~

This is an **illustrative Kotlin applied script snippet**, not a complete `build.gradle.kts` file; the consumer must apply the Java plugin first and apply the script at the right path. If a required type belongs to a different namespace, the IDE/Gradle Kotlin compiler will report a compile error; do not try to "fix" it with a dynamic accessor that does not exist in script plugins.

### 5.3. No dedicated extension contract just by splitting out a file

Suppose an applied script reads:

~~~groovy
def desiredJavaVersion = 17
~~~

`desiredJavaVersion` is a local script variable, **not** a strongly typed extension for consumers to configure in DSL. If you want each module to configure:

~~~groovy
teamJava {
    languageVersion.set(17)
    strictMode.set(true)
}
~~~

you should define an **extension class** with explicit Gradle `Property<T>` or `Provider<T>` properties in a plugin project, such as a binary plugin in an included build, and register it with `extensions.create`. Groovy scripts can still configure extra properties or create dynamic extensions, but lacking a stable typed API with unit tests usually makes maintenance harder.

### 5.4. Custom Task types should live outside large scripts

Common anti-pattern:

~~~groovy
// Anti-pattern excerpt in an applied script:
tasks.register('writeInfo') {
    doLast {
        file("$buildDir/info.txt").text = 'Hello'
    }
}
~~~

Problems: the output is written by the action without being declared as `@OutputFile` or a task output; calling `file(...)`/`buildDir` accesses the project model during execution, which can break Configuration Cache in modern Gradle. The task also lacks a `Property<String>` input and has no isolated way to unit test the file-writing logic.

When you need a task that genuinely produces an artifact, use a custom type such as:

~~~java
// Example Java task class in a binary/convention plugin project,
// requiring plugin project and Gradle API configuration to compile.
package org.example.buildlogic;

import org.gradle.api.DefaultTask;
import org.gradle.api.file.RegularFileProperty;
import org.gradle.api.provider.Property;
import org.gradle.api.tasks.CacheableTask;
import org.gradle.api.tasks.Input;
import org.gradle.api.tasks.OutputFile;
import org.gradle.api.tasks.TaskAction;

import java.io.IOException;
import java.nio.file.Files;

@CacheableTask
public abstract class WriteInfoTask extends DefaultTask {
    @Input
    public abstract Property<String> getText();

    @OutputFile
    public abstract RegularFileProperty getDestination();

    @TaskAction
    public void write() throws IOException {
        var output = getDestination().get().getAsFile().toPath();
        Files.createDirectories(output.getParent());
        Files.writeString(output, getText().get());
    }
}
~~~

The class above is **a plugin component**, not Java source for the demo app. It has typed inputs/outputs so Gradle can track task history and cache behavior. You also need to register the `WriteInfoTask` type in the plugin project and add functional tests with Gradle TestKit; simply pasting the class into `build.gradle` does not create a published plugin.

**Cacheability considerations:** `@CacheableTask` is only valid when the task is deterministic and does not depend on undeclared information or external state — for example, writing the exact text to the specified file. If the task has network side effects, timestamps, or secrets, do not blindly attach `@CacheableTask`.

## 6. Build logic classpath differs from Java application classpath

This is one of the most confusing sources of errors.

| Classpath/source | Contains | When is it used? |
| --- | --- | --- |
| **Gradle API / DSL** | `Project`, `Task`, `JavaCompile`, `Test`, and APIs shipped with the distribution | When Gradle compiles/evaluates build logic |
| **Buildscript/plugin classpath** | Implementation classes of Gradle plugins/build logic dependencies resolved in the right scope | When applied scripts want to use plugin types/external classes |
| **Java `compileClasspath`** | `implementation`/`api` dependencies and appropriate Java outputs | When `compileJava` compiles production code |
| **Java `runtimeClasspath`** | Main outputs and runtime libraries | When the Java program runs |
| **`testCompileClasspath`/`testRuntimeClasspath`** | JUnit API, engine/launcher, test classes, main output | When compiling/running JUnit tests |

For example, in `app/build.gradle`:

~~~groovy
dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'
}
~~~

This makes `StringUtils` importable in **the app's Java source**, not in the applied script `gradle/java-conventions.gradle`:

~~~groovy
// Do not assume this class is on the buildscript classpath:
import org.apache.commons.lang3.StringUtils
~~~

Product code classpaths and Gradle script classpaths are two separate scopes. If build logic genuinely needs to call Commons Lang during **configuration**, that library must be provided as a **build logic** dependency, not crammed into application `implementation` to "try your luck."

### 6.1. Why are core Gradle types usually available?

Gradle exposes APIs such as `Project`, `Task`, `JavaCompile`, `Test`, `Provider`, and `RegularFileProperty` to build scripts. Hence many simple Groovy script plugins can use:

~~~groovy
tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
}
~~~

without declaring a Gradle API dependency in `app/build.gradle`. However, an external plugin-specific type — such as a task class created by Spotless/SpotBugs or an internal tool — is **not** a Gradle core type; its availability depends on the plugin/build logic classpath.

### 6.2. Being able to apply a Plugin ID does not mean class imports always succeed

Two different operations:

1. `pluginManager.apply('some.plugin.id')`: looks up an already-resolvable plugin implementation by ID and applies it to the project.
2. `import com.vendor.gradle.SomeExtension` or `tasks.withType(SomeVendorTask)`: the Groovy/Kotlin script compiler needs to know that **class type**.

There can be cases where a plugin is applied by the consumer, yet another applied script fails to compile importing the type as expected because the script classpath/scope was not designed clearly. When you need to configure an extension by type, a more stable approach is putting plugin dependencies in a **precompiled/binary plugin project** and compiling/testing there.

### 6.3. Script `buildscript { }` is not the best shared solution

Gradle has legacy `buildscript { repositories { ... }; dependencies { classpath '...' } }` to configure the script classpath. It still has use cases, but in a system with many script plugins, having each file resolve a version or define repositories on its own can create:

- Version conflicts among external Gradle plugin dependencies.
- Loss of single-place reviewability.
- Classloader/visibility errors that are hard to reproduce across modules.
- Unnecessary configuration work and maintenance overhead.
- Builds differing between CI and developer machines if versions are not pinned.

This does not mean every `buildscript` usage is wrong; however, for complex shared quality/test conventions, prefer a plugin resolution policy in `settings.gradle` and/or a **`build-logic` included build** with proper dependency declarations.

### 6.4. External plugins in precompiled convention plugins

For precompiled plugins in `build-logic`, the Gradle-documented pattern is declaring the external plugin implementation in the **`build-logic` project's dependencies**, then applying the plugin ID in the precompiled script **without specifying a version there**.

Conceptual structure:

~~~text
build-logic/
  build.gradle
  src/main/groovy/
    company.quality-conventions.gradle
~~~

In `build-logic/build.gradle`, the plugin project pins the external Gradle plugin's version in `dependencies { implementation 'group:artifact:version' }` per vendor docs; in `company.quality-conventions.gradle`, use `plugins { id 'vendor.plugin.id' }` without a `version`.

This is the **plugin project classpath model**, different from Java application `implementation` in a consumer. When `build-logic` is separated, Gradle compiles the plugin script against a managed classpath and allows adding tests before use.

### 6.5. Version Catalog does not automatically solve the plugin implementation classpath

Version catalogs are useful for standardizing versions/aliases; they do not automatically give every applied script extra libraries on the script compiler classpath. For precompiled plugins, plugin aliases/`version` have limitations inside the `plugins { }` block of precompiled scripts; read Gradle/vendor plugin docs to declare implementation dependencies in the right place.

Do not fix a `ClassNotFoundException` by blindly adding to the Java app's `implementation '...'` before determining whether the exception comes from the **build script** or the **Java runtime**.

## 7. Complete example: two Java 17 modules sharing a script plugin

To practice, we create:

- `:core` — Java library with a greeting function.
- `:app` — Java application depending on `:core` with `main`.
- `gradle/java-conventions.gradle` — **applied script plugin** shared by both modules, configuring toolchain, encoding, JUnit Platform, and an inspection task.

### 7.1. Project structure

~~~text
script-plugin-lab/
├── settings.gradle
├── gradlew
├── gradlew.bat
├── gradle/
│   ├── wrapper/
│   │   ├── gradle-wrapper.jar
│   │   └── gradle-wrapper.properties
│   └── java-conventions.gradle
├── core/
│   ├── build.gradle
│   └── src/
│       ├── main/java/demo/core/Greeting.java
│       └── test/java/demo/core/GreetingTest.java
└── app/
    ├── build.gradle
    └── src/
        ├── main/java/demo/app/Main.java
        └── test/java/demo/app/MainTest.java
~~~

The four Gradle Wrapper files must be generated by the actual Gradle Wrapper. Learners cannot create empty files to replace the Wrapper scripts/JAR. If bootstrapping is needed, run `gradle wrapper` on a machine with a compatible Gradle distribution installed and verify `gradle-wrapper.properties`.

### 7.2. Root `settings.gradle`

~~~groovy
rootProject.name = 'script-plugin-lab'
include 'core', 'app'
~~~

Each module has its own `build.gradle`. The root does not need a complex `build.gradle` for this example; Gradle still creates a multi-project build via settings.

### 7.3. Applied script `gradle/java-conventions.gradle`

~~~groovy
// Applied Groovy script plugin: NO plugins {} block here.

pluginManager.withPlugin('java') {
    java {
        toolchain {
            languageVersion = JavaLanguageVersion.of(17)
        }
    }

    tasks.withType(JavaCompile).configureEach {
        options.encoding = 'UTF-8'
    }

    tasks.withType(Test).configureEach {
        useJUnitPlatform()
    }
}

tasks.register('describeConventions') {
    group = 'help'
    description = 'Prints the conventions shared by Java modules.'

    doLast {
        logger.quiet('shared-script: Java 17 | UTF-8 | JUnit Platform')
    }
}
~~~

Line-by-line explanation:

1. No `plugins { }`; this file is applied via `apply from`.
2. `pluginManager.withPlugin('java')` configures once the Java plugin has been applied by the consumer. Both `java-library` and `application` bring in the Java plugin.
3. `java.toolchain.languageVersion` selects Java 17 for supported Gradle Java tasks.
4. `tasks.withType(JavaCompile).configureEach` configures Java compile tasks without forcing immediate realization of all of them.
5. `tasks.withType(Test).configureEach` configures existing and future test tasks in each module to use JUnit Platform. JUnit dependencies still must be declared by consumers separately.
6. `tasks.register('describeConventions')` creates an inspection task in **the applying project**. `logger.quiet` prints during execution and appears even when CLI uses `-q`.
7. No `afterEvaluate`, no resolving dependencies, and no reading/writing files during configuration. This design makes the script less side-effect-prone and more predictable.

One script plugin applied to both modules still produces **two separate task providers**. Each project runs its own tests and uses its own classpaths.

### 7.4. `core/build.gradle`

~~~groovy
plugins {
    id 'java-library'
}

apply from: "$rootDir/gradle/java-conventions.gradle"

repositories {
    mavenCentral()
}

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.12.0'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.12.0'
}
~~~

`java-library` is a core plugin; `apply from` brings the shared conventions into `core`; `testImplementation` supplies the JUnit Jupiter API/engine on the dependency graph; `testRuntimeOnly` ensures the JUnit Platform Launcher is present during test execution. On Gradle 9+, declaring the Launcher explicitly is a safe habit.

Java 17 toolchain, UTF-8, and `useJUnitPlatform()` **are not repeated** in `core/build.gradle` because they reside in the shared script. This allows comparing before and after extracting logic.

### 7.5. `app/build.gradle`

~~~groovy
plugins {
    id 'application'
}

apply from: "$rootDir/gradle/java-conventions.gradle"

repositories {
    mavenCentral()
}

dependencies {
    implementation project(':core')

    testImplementation 'org.junit.jupiter:junit-jupiter:5.12.0'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.12.0'
}

application {
    mainClass = 'demo.app.Main'
}
~~~

The Application plugin creates the `run` task and applies the Java plugin. `implementation project(':core')` creates a project dependency following the API/variant model rather than manually copying the core JAR. The shared script configures Java 17/JUnit for `app` just as it does for `core`.

Do not add `implementation project(':core')` to `core` itself: that would create a self/circular dependency. Do not declare `application` in `core` if `core` is a library with no entry point.

### 7.6. `core/src/main/java/demo/core/Greeting.java`

~~~java
package demo.core;

public final class Greeting {
    private Greeting() {
    }

    public static String message(String rawName) {
        String name = rawName == null ? "" : rawName.strip();
        if (name.isEmpty()) {
            name = "bạn";
        }
        return "Xin chào, " + name + "!";
    }
}
~~~

This is complete Java 17 source. `strip()` has existed since Java 11. The static method `Greeting.message` handles whitespace and `null`; the program requires no Maven libraries beyond the Java standard library.

### 7.7. `core/src/test/java/demo/core/GreetingTest.java`

~~~java
package demo.core;

import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class GreetingTest {
    @Test
    void trimsName() {
        assertEquals("Xin chào, Linh!", Greeting.message(" Linh "));
    }

    @Test
    void fallsBackOnBlank() {
        assertEquals("Xin chào, bạn!", Greeting.message("  "));
    }

    @Test
    void fallsBackOnNull() {
        assertEquals("Xin chào, bạn!", Greeting.message(null));
    }
}
~~~

`core` has three JUnit Jupiter tests. `:core:test` runs core's tests when that task is selected; it does not automatically run `:app:test`. `useJUnitPlatform` is configured by the applied script, not present in `core/build.gradle`.

### 7.8. `app/src/main/java/demo/app/Main.java`

~~~java
package demo.app;

import demo.core.Greeting;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        String name = args.length == 0 ? "Gradle" : args[0];
        System.out.println(Greeting.message(name));
    }
}
~~~

`Main` imports `demo.core.Greeting` from the `:core` project dependency. When running `:app:run`, the Application plugin places the production outputs of `core` and `app` on the runtime classpath.

### 7.9. `app/src/test/java/demo/app/MainTest.java`

~~~java
package demo.app;

import static org.junit.jupiter.api.Assertions.assertEquals;

import demo.core.Greeting;
import org.junit.jupiter.api.Test;

class MainTest {
    @Test
    void coreDependencyIsAvailable() {
        assertEquals("Xin chào, Mai!", Greeting.message(" Mai "));
    }
}
~~~

This is a smoke test ensuring the app test classpath sees the core library. It does not need to spawn a separate process to check `System.out`; app `main` will be verified via the `run` task.

### 7.10. Practice commands and exact output

From the `script-plugin-lab` root:

~~~bash
./gradlew -q :core:describeConventions
./gradlew -q :app:describeConventions
~~~

Each command prints **one line**:

~~~text
shared-script: Java 17 | UTF-8 | JUnit Platform
~~~

This is a marker printed by the task action, not a log emitted during configuration. Both `core` and `app` receive the same conventions because both have `apply from`.

Run tests:

~~~bash
./gradlew :core:test
./gradlew :app:test
./gradlew test
~~~

With the full project, `:core:test` runs 3 methods and `:app:test` runs 1 method. The root task selector `test` selects tests from both subprojects, totaling 4 methods in the demo. `:app:test` may trigger production tasks from `core` to supply compiled classes/JARs, but it does not run `:core:test` by default just because of the project dependency.

Run the application:

~~~bash
./gradlew -q :app:run
./gradlew -q :app:run --args="Lan"
~~~

Java program stdout respectively:

~~~text
Xin chào, Gradle!
~~~

and:

~~~text
Xin chào, Lan!
~~~

`-q` hides most Gradle lifecycle logs, not the Java app's stdout. When you want to inspect the task graph, omit `-q` and add `--dry-run` or `--info`.

### 7.11. Verifying with `javac` and `java` without Gradle

Because the main classes only use the Java standard library, on Linux/macOS you can test manually:

~~~bash
mkdir -p manual-out/core manual-out/app

javac -encoding UTF-8 \
    -d manual-out/core \
    core/src/main/java/demo/core/Greeting.java

javac -encoding UTF-8 \
    -cp manual-out/core \
    -d manual-out/app \
    app/src/main/java/demo/app/Main.java

java -cp "manual-out/core:manual-out/app" demo.app.Main Lan
~~~

Exact Java stdout:

~~~text
Xin chào, Lan!
~~~

This is a Gradle-independent check of the Java API/classpath. It **does not** prove the applied script was executed, because `javac`/`java` do not run Gradle tasks. To verify shared build logic, use `./gradlew :core:describeConventions`, `./gradlew :app:test`, or a Gradle TestKit fixture.

On Windows PowerShell, create the output directories first, put `javac` arguments on one line or use PowerShell-appropriate line continuation, and use `;` instead of `:` in the Java classpath.

### 7.12. Inspecting the real task graph

~~~bash
./gradlew :core:tasks --all
./gradlew :app:tasks --all

./gradlew :core:test --dry-run
./gradlew :app:test --dry-run
./gradlew :app:run --dry-run
~~~

You should see the `describeConventions` task in both modules. `--dry-run` only builds the graph without executing test methods or task actions. Never claim "JUnit passed" based on a dry-run.

To see why tasks ran or were up-to-date:

~~~bash
./gradlew :core:test --info
./gradlew :app:test --info
~~~

`UP-TO-DATE`, `NO-SOURCE`, or `FROM-CACHE` are valid optimization outcomes based on task inputs/outputs; they do not mean the shared script was skipped. If you modify `java-conventions.gradle`, Gradle may need to recompute configuration/inputs and tasks per the change; do not assume every task action will definitely re-execute.

## 8. Testing a script plugin: testable, but lacks a built-in separate test project

One distinction to keep clear: **Java unit tests of app/core** test product code; **functional tests of build logic** verify whether the applied script actually registers/configures tasks as expected. The demo in section 7 only contains Java tests for core/app, so it does not cover every way a script plugin can break.

For example, suppose a developer accidentally edits:

~~~groovy
options.encoding = 'UTF16'
~~~

in the shared script. Java tests might still compile depending on the source, so they do not guarantee catching a policy error. Separate tests or assertions are needed for **build configuration**.

### 8.1. Targeted manual smoke tests

Check individually:

~~~bash
./gradlew -q :core:describeConventions
./gradlew -q :app:describeConventions
./gradlew :core:test
./gradlew :app:test
~~~

These answer:

- Is the shared script applied to both modules?
- Does the marker task exist and execute properly?
- Are each module's test tasks configured with JUnit Platform?
- Is the Java 17 compiler supplied properly?
- When adding a new module, did anyone forget `apply from`?

However, manual smoke tests alone are easy to forget in PRs; automate build logic tests once policies become important.

### 8.2. Gradle TestKit running a real build fixture

Gradle TestKit provides the `GradleRunner` API to run Gradle in an isolated fixture directory. You can copy a script plugin into the fixture, write minimal `settings.gradle`/`build.gradle`, invoke tasks, and assert stdout/task outcomes.

**Important:** testing an `apply from` file **does not necessarily require** `withPluginClasspath()`, because the fixture itself contains the script file. The `withPluginClasspath()` API normally serves plugin classes built with `java-gradle-plugin` when the plugin-under-test is applied via `plugins { id '...' }`; do not assume an applied script file is automatically injected like a binary plugin.

The example below is **a TestKit test project separate** from the demo in section 7. It verifies `apply from` behavior on its own without depending on core/app source code. This proves you **can** test applied script plugins — they just lack the built-in packaging/test harness of a plugin project.

### 8.3. Build logic test project

Directory tree:

~~~text
script-logic-tests/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
└── src/test/java/demo/logic/ScriptPluginFunctionalTest.java
~~~

`settings.gradle`:

~~~groovy
rootProject.name = 'script-logic-tests'
~~~

`build.gradle`:

~~~groovy
plugins {
    id 'java'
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
    testImplementation gradleTestKit()
    testImplementation 'org.junit.jupiter:junit-jupiter:5.12.0'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.12.0'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
~~~

`gradleTestKit()` puts the TestKit APIs on the test project's compile/test classpath. It **does not** configure a test framework automatically; JUnit dependencies and `useJUnitPlatform()` are still required. The TestKit fixture uses a Gradle distribution matching the TestKit runtime environment or explicitly specified, so manage the Gradle version when testing compatibility.

### 8.4. File `src/test/java/demo/logic/ScriptPluginFunctionalTest.java`

~~~java
package demo.logic;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

import org.gradle.testkit.runner.BuildResult;
import org.gradle.testkit.runner.GradleRunner;
import org.gradle.testkit.runner.TaskOutcome;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class ScriptPluginFunctionalTest {
    @TempDir
    Path fixtureRoot;

    @Test
    void appliesScriptFromFixture() throws IOException {
        Path scripts = Files.createDirectories(
            fixtureRoot.resolve("gradle")
        );

        Files.writeString(
            fixtureRoot.resolve("settings.gradle"),
            "rootProject.name = 'fixture'\n"
        );

        Files.writeString(
            fixtureRoot.resolve("build.gradle"),
            "plugins { id 'java' }\n" +
            "apply from: 'gradle/conventions.gradle'\n"
        );

        Files.writeString(
            scripts.resolve("conventions.gradle"),
            "tasks.register('proof') {\n" +
            "    doLast { logger.quiet('script-ok') }\n" +
            "}\n"
        );

        BuildResult result = GradleRunner.create()
            .withProjectDir(fixtureRoot.toFile())
            .withArguments("proof", "--quiet")
            .build();

        assertTrue(result.getOutput().contains("script-ok"));
        assertNotNull(result.task(":proof"));
        assertEquals(
            TaskOutcome.SUCCESS,
            result.task(":proof").getOutcome()
        );
    }
}
~~~

This is a Java 17/JUnit test that **compiles** in the test project above. It creates Gradle fixture sources **before `GradleRunner` runs**, then asserts:

- The `apply from` script loads the right file.
- Task `proof` is registered.
- Task execution prints `script-ok`.
- The task outcome is `SUCCESS`.

TestKit runs an actual Gradle build separate from the JUnit test process. If you want to test the demo's **real `java-conventions.gradle` script**, instead of creating a minimal inline fixture script, the test must **copy the real source script** into the temp fixture or configure an exact absolute/relative location and assert Java compiler options, `Test` task framework, and the desired toolchain.

When running from `script-logic-tests`:

~~~bash
./gradlew test
~~~

The test project's JUnit report is at `build/reports/tests/test/index.html`. **Do not claim this TestKit fixture ran the core/app demo**: it only tests a small applied script constructed inside the test.

### 8.5. Testing limitations of applied script plugins vs plugin projects

| Issue | Applied script | Precompiled/binary plugin |
| --- | --- | --- |
| Getting script source into fixture | Requires explicit path/file copy | Has plugin artifact/classpath and ID |
| Assertions on applying by ID | No standalone plugin ID | Yes |
| Unit testing compiled plugin classes | No natural separate typed project | Has independently compiled custom types/classes |
| TestKit `withPluginClasspath()` | Does not auto-inject `apply from` files | Normally supported via `java-gradle-plugin` and plugin-under-test metadata |
| Dependency/plugin classpath | Must set up fixture just like consumer | Plugin project declares dependencies explicitly |
| Testing multiple Gradle versions | Can specify GradleRunner distribution, but fixture must stay compatible | Also possible, fits a clean CI matrix |
| Testing configuration cache | Must test actual task execution/configuration | Can design targeted fixtures and assertions |

TestKit does not "automatically turn a Groovy script into a strongly typed plugin." It simply runs a build and observes behavior. When logic involves state, algorithms, or complex file transformations, extracting custom types into a plugin project gives a much better foundation for unit/functional tests.

### 8.6. Running tests twice and checking Configuration Cache

A practical smoke test:

~~~bash
./gradlew :core:describeConventions --configuration-cache
./gradlew :core:describeConventions --configuration-cache
~~~

The first run can store the configuration cache; the second run can reuse it if no inputs changed and all build logic/tasks are compatible. There is **no guarantee** of a cache hit every time: Gradle version, state, build script edits, file inputs, or plugins can invalidate the cache.

`apply from` script plugins **do not automatically forbid Configuration Cache**. Rather, how code inside the script accesses `Project`/`Task` at execution time or performs side effects during configuration causes incompatibility. Therefore, **separating configuration from execution and declaring inputs/outputs properly** matters more than the file format.

## 9. Typing/classpath/testing errors to analyze individually

### 9.1. `Plugin with id ... not found`

Common causes are an unresolved external plugin, or a script plugin using `apply plugin:` when the plugin implementation is not on the classpath. Distinguish:

- `plugins { id 'external.id' version 'x.y.z' }` in a consumer's main build file participates in plugin resolution.
- `apply plugin: 'external.id'` does not declare a version by itself.
- Precompiled plugins using external plugins need the dependency on the plugin project and the ID without a version in the precompiled script.
- Binary plugins use `pluginManager.apply` with the appropriate plugin implementation classpath.

Do not add external plugin implementations to `app.dependencies.implementation` because that targets the wrong classpath.

### 9.2. `Could not find method java()` or `unknown property options`

If a shared script calls `java { ... }` before the Java plugin is applied, the extension may not exist yet. Have the consumer declare `plugins { id 'java-library' }` or use `pluginManager.withPlugin('java')`. If `options` is referenced in a context that is not a `JavaCompile` task, check `tasks.withType(JavaCompile).configureEach` and Groovy closure braces.

### 9.3. `Unresolved reference: java / implementation / test` in a Kotlin DSL applied script

Kotlin applied scripts **do not have type-safe accessors** like main build scripts. Use standard Gradle APIs, such as `extensions.configure(JavaPluginExtension::class.java)`, `tasks.withType(JavaCompile::class.java)`, or dependency configurations by string name. Do not copy snippets from a precompiled plugin into an applied Kotlin script without adjusting the DSL.

### 9.4. `MissingPropertyException` from dynamic Groovy

A misspelled Groovy property name may fail only when the callback is evaluated. Test at least one fixture with the right plugin/model and check the configured property. If a callback is only triggered for a certain module type, test that module type; `./gradlew help` at the root may not touch the buggy code path.

### 9.5. `NoClassDefFoundError` or `ClassNotFoundException`

First determine whether the stack trace occurs during **build configuration** or **Java execution**:

- If a build script cannot import a class, check the buildscript/plugin classpath.
- If Java source cannot import a class, check `compileClasspath`.
- If Java runtime lacks a class, check `runtimeClasspath`/`testRuntimeClasspath`.
- If a class existed in one plugin version and disappeared after an upgrade, check Gradle/plugin compatibility and dependency conflicts.

Do not try to fix everything with `--refresh-dependencies` or deleting `~/.gradle`; caching does not fix a wrong dependency scope.

### 9.6. `Task with name 'test' not found`

A script applied to a project without the Java plugin that immediately calls `tasks.named('test')` will fail. Options:

- Have the consumer apply the Java plugin before the applied script.
- Use `pluginManager.withPlugin('java')`.
- Use `tasks.withType(Test).configureEach` to configure Test tasks as they are created.
- Check the module type; not every module (docs/root aggregator) has a `test` task.

### 9.7. Task is registered but re-runs incorrectly

If a task action reads files or environment variables directly without declaring inputs, Gradle lacks enough information for accurate up-to-date/caching checks. If the task reads mutable `Project` state during execution, Configuration Cache can also error out. Switch to a typed task with `Property<T>`, `RegularFileProperty`, `@Input`/`@OutputFile`, and Provider wiring.

### 9.8. CI passes even though shared logic was removed

If the test suite only runs business Java tests, a compiler encoding, Checkstyle, or feature-gate policy can disappear without tests failing. Add **build logic functional tests** or explicit assertions on task types, plugin application, report configuration, and artifact metadata. A marker task like `describeConventions` checks "it was applied," which is not enough to prove **all conventions** are accurate.

## 10. When should you migrate to a precompiled convention plugin?

Signals to migrate:

1. The shared script is applied across many modules and has multiple plugin/version dependencies.
2. The build script contains class/type imports from external plugins.
3. Custom extensions and tasks must be configured by consumers with type safety.
4. Changes to shared logic require code review and automated regression tests.
5. The IDE struggles with refactoring/go-to-definition, and dynamic DSL fails late.
6. Configuration cache/isolated projects or performance tuning becomes important.
7. You want semver for build logic policies and reusability across builds.
8. Build logic bugs affect multiple repos and must be tested before distribution.

### 10.1. Migrating from `gradle/java-conventions.gradle` to included build `build-logic`

Illustrative layout:

~~~text
project/
├── settings.gradle
├── build-logic/
│   ├── settings.gradle
│   ├── build.gradle
│   └── src/main/groovy/
│       └── company.java-conventions.gradle
├── core/build.gradle
└── app/build.gradle
~~~

Root `settings.gradle`:

~~~groovy
pluginManagement {
    includeBuild('build-logic')
}

rootProject.name = 'script-plugin-lab'
include 'core', 'app'
~~~

`build-logic/settings.gradle`:

~~~groovy
rootProject.name = 'build-logic'
~~~

`build-logic/build.gradle`:

~~~groovy
plugins {
    id 'groovy-gradle-plugin'
}

repositories {
    gradlePluginPortal()
    mavenCentral()
}
~~~

`build-logic/src/main/groovy/company.java-conventions.gradle`:

~~~groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
}

tasks.withType(Test).configureEach {
    useJUnitPlatform()
}
~~~

Consumer `core/build.gradle` after migration:

~~~groovy
plugins {
    id 'java-library'
    id 'company.java-conventions'
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.12.0'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.12.0'
}
~~~

Consumer `app/build.gradle` is similar, swapping in the `application` plugin and keeping `implementation project(':core')`/`mainClass`. **Remove the old `apply from`** once the precompiled plugin is applied by ID to avoid duplicate configuration.

The snippets above are a **migration skeleton**; if `build-logic` has external plugin dependencies or custom source classes, add `dependencies`/plugin metadata per Gradle documentation. Do not paste both approaches side by side into a running project without checking compatibility.

### 10.2. Specifics of Groovy precompiled script plugins

A precompiled Groovy script plugin in `src/main/groovy` derives its ID from its filename (for example, `company.java-conventions`). Per Gradle documentation, **Groovy precompiled script plugins do not use package declarations** the way their Kotlin counterparts do; do not add `package com.example` at the top of the file expecting Kotlin-style plugin ID derivation.

For external plugins, the version goes in `build-logic` dependencies; do not put `version 'x.y.z'` inside `plugins { }` of a precompiled script. Likewise, do not use `apply false` in a precompiled plugin script; version policy comes from the plugin project's classpath.

### 10.3. When is a binary plugin better?

If you are only configuring Java 17/JUnit, a precompiled convention plugin is usually enough. If you are building:

- Custom Gradle task types with annotations/Providers.
- A DSL extension like `companyQuality { strictMode.set(true) }`.
- Complex verification rules, services, caching, and lifecycle logic.
- A plugin that needs to be published as a JAR for multiple builds/teams.
- Java/Kotlin class-level unit tests and TestKit cross-version tests.

then a binary plugin is a better fit. It is written as a class implementing `Plugin<Project>`, built with the Gradle plugin development plugin, and registered with an ID. Consumers still apply it with `plugins { id '...' }`, while the implementation is compiled, tested, and published as a proper artifact.

### 10.4. A safe migration roadmap

1. **Freeze behavior**: inventory modules using `apply from`, plugins, tasks, and expected compiler/test/report configuration.
2. **Add smoke/functional tests** for the current script plugin.
3. **Create the `build-logic` included build** with the precompiled script plugin.
4. **Move invariant configuration first**, such as toolchain/encoding/test framework, leaving complex custom tasks for later.
5. **Apply the new plugin in one module**, remove `apply from` in that module, run `:module:build`, and test configuration cache.
6. **Compare task graphs and outputs** before and after, not just build success.
7. **Roll out to other modules** once CI passes.
8. **Extract custom typed tasks** into binary classes if needed; add TestKit tests.
9. **Remove the old script file** so there are not two sources of truth.
10. **Document ownership/version policy** for `build-logic` so future Gradle/plugin upgrades are safe.

Do not migrate solely because "there is a `.gradle` file"; actual maintenance burden, classpath complexity, and testing needs are the right criteria.

## 11. Anti-patterns to avoid in shared scripts

| Anti-pattern | Problem | Fix |
| --- | --- | --- |
| `plugins { }` in an `apply from` file | Not supported in script plugins | Consumer `plugins { }` or precompiled plugin |
| Calling `tasks.create`/`getByName` wholesale | Eager task realization | `tasks.register`, `named`, `configureEach` |
| Using `allprojects/subprojects` to mutate state across projects | Cross-project coupling, hinders isolated projects | Per-module convention plugins |
| Importing external plugin classes not on the script classpath | Compile-time class not found | Explicit `build-logic` dependencies/plugin classpath |
| Mixing app `implementation` with buildscript classpath | Wrong scope | Separate application vs build logic deps |
| `afterEvaluate` to patch plugin ordering | Hard to predict and timing-dependent | `pluginManager.withPlugin`, Providers |
| Making HTTP calls/writing files at script top level | Side effects during configuration | Typed tasks with declared inputs/outputs |
| Writing files in `doLast` without declaring outputs | Broken up-to-date/cache checks | `@OutputFile`/`RegularFileProperty` |
| Reading `project` inside task action with Configuration Cache | Can break cache compatibility | Capture task inputs via Providers |
| Copying internal scripts across repos without pinning versions | Drift and lack of review | Versioned plugin artifact/convention workflow |
| Unit tests only checking business code | Build policy goes untested | `GradleRunner` functional fixtures |
| No regression tests for migration | Behavior changes silently | Compare task graph, compiler options, outputs |
| Applying plugin to a module without Java | `java` extension/task missing | Consumer applies plugin, or `withPlugin` guard |
| Trying to build typed extensions with ad-hoc `ext.someFlag` | Hard to validate/IDE refactor | Extension class using `Property<T>` |
| Running `clean build` after every change | Loses incremental build benefits | Fix input/output tracking |

## 12. Layer-by-layer error diagnosis

~~~text
Wrong command or which module failed?
             |
             v
Was the script plugin applied to the right project/path?
             |
             v
Did the build fail at configuration or task execution?
             |
    +--------+--------+
    |                 |
 configuration     execution
    |                 |
    v                 v
plugins block?    Missing task input/output?
plugin present?   Java runtime classpath?
script classpath? configuration cache violation?
    |                 |
    +--------+--------+
             |
             v
Is it a Gradle build logic type/classpath error or Java app error?
             |
             v
Minimal Gradle fixture + --stacktrace/--info
             |
             v
Fix API/plugin scope, add functional regression test
~~~

Useful commands:

~~~bash
./gradlew :core:tasks --all
./gradlew :app:tasks --all
./gradlew :app:test --dry-run
./gradlew :app:test --stacktrace
./gradlew :app:test --info
./gradlew :core:describeConventions --configuration-cache
~~~

To tell what kind of error occurred, read **the first part of the stacktrace where the specific script/class failed**, not just the final "BUILD FAILED" line. If the exception involves build script compilation, check Groovy/Kotlin DSL and plugin classpath; if `JavaCompile`, check Java code/`compileClasspath`/toolchain; if test runtime, check JUnit launcher/engine and `testRuntimeClasspath`.

## 13. Practice exercises with answers

### Exercise 1 — Identifying a script plugin

A file `gradle/java-conventions.gradle` is used via `apply from:`. Does it automatically get a `java-conventions` plugin ID? **No.** Automatic IDs come from properly registered precompiled script plugins or binary plugins, not just any Groovy file.

### Exercise 2 — Where does `plugins { }` go?

If you want `core` to apply the Java Library plugin, put `plugins { id 'java-library' }` in `core/build.gradle` or convert the shared logic into a precompiled plugin. Do not place `plugins { }` directly inside a script applied via `apply from`.

### Exercise 3 — Groovy typing error

A learner wrote `options.encodng = 'UTF-8'`. Why might this fail late? Because of Groovy DSL dynamic property resolution; the task callback might only execute when that task/type is configured. Fix it to `options.encoding` and add a fixture test.

### Exercise 4 — Does a Kotlin applied script have a `java { }` accessor?

No automatic type-safe model accessors. When needed, use `extensions.configure(JavaPluginExtension::class.java)`, typed task APIs, and ensure the Java plugin is already applied. Do not copy precompiled Kotlin script code without adapting it.

### Exercise 5 — Separating application dependencies and build logic dependencies

`app.dependencies.implementation 'org.apache.commons:commons-lang3:3.17.0'` lets the Java app import Commons Lang. Does it put Commons Lang onto the Groovy script plugin classpath? **No, not by default.** Build logic needs dependencies on the appropriate buildscript/plugin build classpath.

### Exercise 6 — How many modules receive the script?

If both `core` and `app` call `apply from: "$rootDir/gradle/java-conventions.gradle"`, there will be `:core:describeConventions` and `:app:describeConventions`. There is no single shared `:describeConventions` task at the root unless the root also registers it.

### Exercise 7 — Removing the shared script from `app`

Delete `apply from` in `app/build.gradle` while keeping it in `core`. `:app:describeConventions` ceases to exist, while `:core:describeConventions` remains. This is a quick way to verify per-project scope.

### Exercise 8 — Do passing Java tests prove quality policy?

Not necessarily. Java tests verify Java code behavior and may not assert Java compiler encoding, reporting rules, or registered tasks. Use build logic functional tests to verify policies.

### Exercise 9 — Does TestKit need `withPluginClasspath()` for `apply from`?

Not necessarily. If the fixture creates `gradle/conventions.gradle` itself and the build script uses `apply from` on that file, TestKit loads the script file through the fixture's Gradle runtime. `withPluginClasspath()` is specifically for injecting a compiled plugin-under-test into the build when a plugin has an ID/classpath from a plugin project.

### Exercise 10 — Should you put `doLast { file("$buildDir/report.txt").text = ... }` in a shared script?

No, not if you expect reliable caching/up-to-date/Configuration Cache behavior. Create a typed task with `@Input`, `@OutputFile`, and Provider APIs, then test it with TestKit. If it is only a one-off utility, at minimum declare outputs and avoid reading mutable `Project` state inside the action.

### Exercise 11 — When should you use a convention plugin?

When the same script is used widely, has plugin classpath dependencies, custom DSL/task types, and requires functional tests/IDE refactoring. Precompiled script plugins suit internal conventions; binary plugins suit complex logic and publishing.

### Exercise 12 — Running twice with Configuration Cache

Run `./gradlew :core:describeConventions --configuration-cache` twice. If the second run hits the cache, it shows configuration was properly reused; the task action still runs when the task is selected, because `describeConventions` has no declared outputs/up-to-date contract. Do not print a marker only during configuration and expect to see it on every invocation.

### Exercise 13 — Plugin ordering

A shared script configures the `java` extension, but a module has not applied Java. Use `pluginManager.withPlugin('java')` or require the consumer to apply `java`/`java-library`/`application`. Do not use `afterEvaluate` as a default solution.

### Exercise 14 — Migration workflow

Move `gradle/java-conventions.gradle` to `build-logic/src/main/groovy/company.java-conventions.gradle`, configure `groovy-gradle-plugin` and `pluginManagement.includeBuild`, and apply `id 'company.java-conventions'`. Be sure to **remove the old `apply from`**, check tasks/tests/output/Configuration Cache, and run regression tests.

## 14. End-of-article checklist

1. Understood that `apply from:` loads a script into the target project without automatically creating a plugin ID?
2. Distinguished script plugins, precompiled script plugins, and binary plugins?
3. Know that `plugins { }` **cannot be used inside an applied script**?
4. Do consumers apply required plugins before the script accesses their model elements?
5. Does the script use `pluginManager.withPlugin` when configuring based on plugin timing?
6. Is the root script path stable across modules, CI, and developers?
7. Distinguished **Gradle buildscript/plugin classpath** from Java `implementation`/`testImplementation` classpaths?
8. For external Gradle plugin types, declared dependencies on the right classpath and pinned versions?
9. Avoided assuming Kotlin applied scripts have type-safe model accessors like main/precompiled scripts?
10. For dynamic Groovy DSL, have a functional fixture test catching property/task wiring bugs?
11. Using `tasks.register`, `named`, and `configureEach` instead of eager APIs where appropriate?
12. No file creation/network calls during configuration when they belong in execution?
13. Custom tasks have typed `Property<T>`, `@Input`, `@OutputFile`, and clear task actions?
14. Testing both Java product code **and** functional tests for shared build logic?
15. Understand how a TestKit `apply from` fixture differs from plugin-under-test ID/classpath?
16. Distinguished Configuration Cache from up-to-date checking and Build Cache?
17. Have a migration path to precompiled/binary plugins when the script grows?
18. When migrating, removed the old source and verified behavior and task graphs before/after?

## 15. Official Gradle documentation

- [Gradle — Introduction to Plugins](https://docs.gradle.org/current/userguide/plugins.html): plugin types, `apply from` examples, and the role of applied scripts in the ecosystem.
- [Gradle — Working with Plugins](https://docs.gradle.org/current/userguide/plugins_intermediate.html): plugin application, `plugins { }` DSL, and restrictions in script plugins.
- [Gradle — Implementation Options for Plugins](https://docs.gradle.org/current/userguide/implementing_gradle_plugins.html): comparing script, precompiled, and binary plugins, maintainability recommendations.
- [Gradle — Precompiled Script Plugins](https://docs.gradle.org/current/userguide/implementing_gradle_plugins_precompiled.html): plugin IDs, build-logic classpath, external plugin versions, Groovy/Kotlin conventions.
- [Gradle — Sharing Build Logic](https://docs.gradle.org/current/userguide/sharing_build_logic_between_subprojects.html): `buildSrc`, included builds, and convention plugins.
- [Gradle — Kotlin DSL Primer](https://docs.gradle.org/current/userguide/kotlin_dsl.html): type-safe model accessors and exceptions for applied scripts.
- [Gradle — Testing Build Logic with TestKit](https://docs.gradle.org/current/userguide/test_kit.html): `GradleRunner` fixtures, outputs/outcomes, plugin classpath.
- [Gradle — Testing Plugins](https://docs.gradle.org/current/userguide/testing_gradle_plugins.html): unit/functional testing and plugin development lifecycle.
- [Gradle — Task Configuration Avoidance](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html): `tasks.register`, `tasks.named`, `configureEach`.
- [Gradle — Lazy Configuration](https://docs.gradle.org/current/userguide/lazy_configuration.html): `Property<T>`/`Provider<T>` and wiring.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): configuration-time side effects, execution-time restrictions.
- [Gradle — Custom Tasks](https://docs.gradle.org/current/userguide/implementing_custom_tasks.html): typed task classes, inputs/outputs, and task actions.