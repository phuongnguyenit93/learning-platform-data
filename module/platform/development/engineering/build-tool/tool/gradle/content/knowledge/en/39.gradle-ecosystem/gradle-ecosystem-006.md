# Kotlin Multiplatform: Targets, Source Sets, and the Role of the Plugin in Gradle

**Kotlin Multiplatform (KMP)** lets you share Kotlin code across multiple platforms, such as JVM/backend, Android, iOS, JavaScript/Node.js, WebAssembly, macOS, and Linux. However, **Gradle** does not inherently know how to compile a Kotlin directory into JVM bytecode, JavaScript, or a native library. That work is performed by the **Kotlin Multiplatform Gradle plugin** (`org.jetbrains.kotlin.multiplatform`): the plugin defines the target–compilation–source-set model, registers tasks, manages dependencies, selects toolchains, and publishes artifact variants for consumers.

This lesson belongs to the **Gradle Ecosystem** section of *Build Tool Gradle* and answers **"Kotlin Multiplatform: Targets, Source Sets, and the Role of the Plugin"**. The focus is build design rather than re-learning Kotlin syntax: how to apply the plugin, why `commonMain` is not a JVM module, how `jvm()` and `js { nodejs() }` create tasks, `dependsOn` relationships between source sets, the default hierarchy template, `expect`/`actual`, declaring dependencies and tests, Gradle Module Metadata/variant-aware resolution, Java 17 interoperability, Android/iOS constraints, testing, and diagnostics.

The hands-on part is **a complete project with two Gradle modules**: `:shared` uses Kotlin Multiplatform to produce JVM and JS/Node variants, and `:app` is a Java 17 application consuming the JVM variant of `:shared` via `implementation(project(":shared"))`. Kotlin files, Java files, Gradle Kotlin DSL, runnable tests, and **exact Java stdout** are included. Configuration snippets for Android/iOS, publishing, or advanced hierarchies are explicitly marked as illustrative and not mixed unconditionally into the runnable project.

**Versions and compatibility as of 2026-11-09:** The latest stable Kotlin and KMP plugin published in Kotlin documentation is **2.4.21** (2026-10-08). The *Kotlin Multiplatform Compatibility Guide* states KMP 2.4.20–2.4.21 supports up to **Gradle 9.7.0**. Therefore the example uses **KMP 2.4.21 + Gradle Wrapper 9.7.0 + JDK 17**. Do not assume Gradle 9.8/9.9, even though newer, falls within the official compatibility range of plugin 2.4.21; check release notes/compatibility guides whenever changing any component. Android adds AGP and SDK compatibility, while Apple adds Xcode/host constraints.

## 1. What Problem Does KMP Solve?

Suppose you have:
- A backend running on JVM/Java.
- A web client running in the browser or Node.js.
- Mobile apps running on Android and iOS.
- Multiple apps needing **the same validation rules, data models, pricing algorithms, and business logic**.

If each platform re-implements the logic, you risk code duplication and diverging behavior. KMP lets you place platform-independent parts in `commonMain`, then compile them together with platform-specific code for each **target**:

~~~text
                    src/commonMain/kotlin
                   Validation + shared business rules
                          /       \
                         /         \
             src/jvmMain/kotlin   src/jsMain/kotlin
                 JVM APIs          JavaScript APIs
                     |                 |
                    jvm()             js { nodejs() }
                     |                 |
               JVM class/JAR     JavaScript modules
                     |                 |
               Java application   Node.js consumer
~~~

**There is no "universal JAR" that runs on every platform.** Kotlin/JVM generates JVM bytecode; Kotlin/JS generates JavaScript; Kotlin/Native generates binaries or `.klib` per native target; Kotlin/Wasm uses its own pipeline. KMP lets you **share source/API** and emit artifacts tailored to each target.

Do not equate KMP with **Compose Multiplatform**. Compose provides a shared UI framework that can be used inside KMP, but it is not required to use KMP. A pure-logic validation/DTO library may have no Compose at all.

## 2. Three Core Layers: Plugin → Target → Source Set

| Component | Definition | Example |
| --- | --- | --- |
| **Gradle project/module** | Build configuration unit with `build.gradle.kts` | `:shared`, `:app` |
| **KMP plugin** | Extends Gradle model for Multiplatform | `kotlin("multiplatform") version "2.4.21"` |
| **Target** | A platform/compilation backend the plugin knows how to build for | `jvm()`, `js()`, `iosArm64()` |
| **Compilation** | A compilation configuration inside a target | `main`, `test` |
| **Kotlin source set** | A group of sources/resources/dependencies shared across compilations/targets | `commonMain`, `jvmMain`, `jsTest`, `iosMain` |
| **Execution environment** | Where binaries/tests for a target run | Node.js, browser, JVM, simulator/device |
| **Gradle task** | Concrete unit of work registered by the plugin per target | `compileKotlinJvm`, `jvmTest`, `jsNodeTest` |
| **Variant/publication** | Artifacts and Gradle attributes so consumers select the right platform | JVM JAR, JS variant, KMP root metadata |

The three terms **target**, **compilation**, and **source set** are distinct:

- **Target** answers "compile **for which platform**?"
- **Compilation** answers "is it the **main/test/custom** compilation of that target?"
- **Source set** answers "**which source files and dependencies** are compiled together and reused by compilation(s)?"

For example, `jvm()` creates a JVM target with default `main` and `test` compilations. KMP manages `jvmMain` and `jvmTest` alongside `commonMain`/`commonTest` in the source dependency graph. `js { nodejs() }` defines a JavaScript target plus the Node.js test/execution environment; it does not produce Java class files.

## 3. The Actual Role of the Kotlin Multiplatform Gradle Plugin

Simply putting `.kt` files into a Java Gradle project does not make Gradle's core Java plugin turn them into KMP. The KMP plugin performs the following:

1. **Creates the `kotlin { }` Gradle extension** for targets, source sets, compiler options, and dependencies.
2. **Registers Kotlin compilation tasks** per target/backend, output locations, and task dependencies.
3. **Manages compiler/stdlib/tooling** matching the Kotlin version and targets, within Gradle/plugin compatibility limits.
4. **Builds the source set hierarchy**, including common, shared, intermediate, and platform source sets for the declared targets.
5. **Restricts APIs**: common code may only reference APIs available across all targets that the source set compiles into.
6. **Wires source set dependencies** and lets Gradle resolve platform-specific variants of multiplatform libraries.
7. **Creates testing tasks** per target, such as JUnit on JVM, Mocha on Node.js, and appropriate native runners.
8. **Manages JVM/JS/Native toolchains and execution environments** according to backend and host capabilities.
9. **Supports Gradle metadata/publications**: JVM artifacts, JS artifacts, native artifacts, and the root Kotlin Multiplatform publication when using `maven-publish`.
10. **Integrates with the IDE import/model**, exposing source sets, targets, and dependencies to KMP-aware IDEs.

The plugin **does not automatically download a valid Android SDK/Xcode or conjure an iOS simulator on Windows**. Toolchains/backends and build hosts still have their own prerequisites. The plugin also **does not guarantee every third-party JVM library has JS/native variants**.

## 4. Plugin ID, Version, and How to Apply It

In `shared/build.gradle.kts`:

~~~kotlin
plugins {
    kotlin("multiplatform") version "2.4.21"
}
~~~

Equivalent syntax:

~~~kotlin
plugins {
    id("org.jetbrains.kotlin.multiplatform") version "2.4.21"
}
~~~

**Choose only one of the two forms**, never apply the plugin twice. The full plugin ID is `org.jetbrains.kotlin.multiplatform`; `kotlin("multiplatform")` is Kotlin DSL shorthand/alias for that plugin ID, **not a target or source set**. The KMP plugin version tracks the Kotlin compiler line (here `2.4.21`), not the Gradle version.

In a large multi-project build, you can declare the plugin version once at the root:

~~~kotlin
// Root build.gradle.kts (alternative version-management strategy fragment):
plugins {
    kotlin("multiplatform") version "2.4.21" apply false
}
~~~

Then apply it in `:shared`:

~~~kotlin
// shared/build.gradle.kts when root already declared the plugin:
plugins {
    kotlin("multiplatform")
}
~~~

This is a **version-management configuration fragment**; do not paste it into the runnable demo below because the demo pins the version directly in `:shared`. `apply false` only brings the plugin/version into the plugin resolution scope; it **creates no targets or source sets on the root**.

Plugin versions can be managed via a version catalog (`gradle/libs.versions.toml`) or convention plugins, provided you understand repository resolution and Gradle plugin marker dependencies. **Maven Central for code dependencies does not guarantee plugin markers resolve**; the Gradle Plugin Portal or `pluginManagement.repositories` must fit your organization's setup.

## 5. A Target Is a Platform, Not a Source Folder

A KMP library:

~~~kotlin
kotlin {
    jvm()

    js {
        nodejs()
    }
}
~~~

This means the library has **two target backends**: Kotlin/JVM and Kotlin/JS, with Node.js as the JS test/runtime environment. The plugin creates corresponding tasks. Each target can have compilations, and compilations consume multiple source sets. **It does not mean there are only two source directories**: `commonMain` and `commonTest` exist as well.

### Common Targets

| KMP Target DSL | Platform | Typical Output / Capability |
| --- | --- | --- |
| `jvm()` | JVM | Kotlin/JVM bytecode/JAR; consumable by Java/JVM Gradle modules |
| `js { nodejs() }` | JavaScript | Node.js tests/app JS output |
| `js { browser() }` | JavaScript | Browser JS output; separate browser test runner/config |
| `wasmJs { browser() }` | WebAssembly JS interop | Wasm for web/browser runtime per toolchain |
| `wasmWasi { nodejs() }` or `wasmtime()` | WebAssembly + WASI | Wasm/WASI runtime with specific constraints |
| `linuxX64()` | Kotlin/Native | Linux x64 native library/executable via `binaries` |
| `mingwX64()` | Kotlin/Native | Windows x64 native |
| `macosArm64()` | Kotlin/Native | macOS ARM64 |
| `iosArm64()` | Kotlin/Native | iOS device ARM64 |
| `iosSimulatorArm64()` | Kotlin/Native | iOS simulator ARM64 |
| `androidLibrary { ... }` with Android-KMP library plugin | Android/KMP | Android library variant and Android-specific source sets/tooling |

This list is non-exhaustive, and **specific target DSLs can change across Kotlin/AGP versions**. Modern Android integration differs from legacy `androidTarget`; the Android section near the end explains this.

### One Platform Can Have Multiple Target Architectures

`iosArm64()` and `iosSimulatorArm64()` are not "two source sets for the same target". They are **two native targets**, each with its own platform source sets; the plugin can create `iosMain` to share code between them when the default hierarchy template applies.

### Do Not Confuse JS and Wasm

`js { nodejs() }` uses the **Kotlin/JS compiler**. `wasmJs { nodejs() }` uses the **Kotlin/Wasm backend**; even when both run on Node, their artifacts, compilers, and APIs differ. An npm JS library does not automatically work as a Kotlin/Wasm library.

## 6. Source Sets: Where Code, Resources, and Dependency Scopes Live

Typical layout:

~~~text
shared/
└── src/
    ├── commonMain/
    │   ├── kotlin/
    │   └── resources/
    ├── commonTest/
    │   └── kotlin/
    ├── jvmMain/
    │   └── kotlin/
    ├── jvmTest/
    │   └── kotlin/
    ├── jsMain/
    │   └── kotlin/
    └── jsTest/
        └── kotlin/
~~~

| Source Set | Used Where | What APIs Can It Call? |
| --- | --- | --- |
| `commonMain` | Main compilations of **every declared target** | Kotlin common stdlib, multiplatform dependencies, `expect` declarations |
| `commonTest` | Test compilations of all targets | `kotlin.test` and shared test helpers |
| `jvmMain` | `jvm` target main compilation | Common APIs, JVM APIs like `java.time`, JVM libraries |
| `jvmTest` | `jvm` target test compilation | Common + JVM test APIs |
| `jsMain` | `js` target main compilation | Common + JS APIs, JS/npm-compatible libraries |
| `jsTest` | `js` target test compilation | Common + JS test environment/APIs |
| `iosMain` | Main for the iOS target group when generated by hierarchy | Common + APIs valid across that iOS group |
| `appleMain` | Main for the Apple target group when generated by hierarchy | Common + APIs valid across Apple targets |

**A Kotlin source set is not identical to Gradle Java's `sourceSets.main`.** KMP uses a source set hierarchy where a single compilation combines multiple Kotlin source sets. One Gradle project can have **multiple targets**, each with its own outputs and variants. Do not carry Java plugin source-set assumptions into KMP without checking the API.

### Code-Sharing Rules

- Logic that calls no platform-specific APIs → `commonMain`.
- JVM-only functionality → `jvmMain`.
- JS-only functionality → `jsMain`.
- APIs shared across a platform family such as iOS → intermediate source set if supported by the hierarchy.
- Tests runnable on every target → `commonTest`.
- Tests requiring JVM reflection/filesystem/Mockito/JUnit → `jvmTest`, not `commonTest`.
- Tests using JS-only code/Node.js packages → `jsTest`.

**A common source set may only reference APIs valid for every target that compiles it.** `import java.time.LocalDate` in `commonMain` of a JVM+JS module will fail to compile: that Java API does not exist on JS.

## 7. Source Set Hierarchy and `dependsOn`: Different from Gradle Task Dependencies

When source set B `dependsOn` source set A, B **sees declarations/dependencies from A** and B's compilation includes A's code. Conceptual view:

~~~text
commonMain
   |
   +-- jvmMain
   |
   +-- jsMain

commonTest
   |
   +-- jvmTest
   |
   +-- jsTest
~~~

In KMP, `dependsOn` is a **source set dependency**: linking source/code visibility. It is **not the same as**:
- `tasks.named("test") { dependsOn("compileKotlinJvm") }`: Gradle task execution dependency.
- `dependencies { implementation(project(":shared")) }`: Gradle project/library dependency.
- `commonMain.dependencies { implementation("...") }`: external library dependency.

All of these are coordinated by the Gradle plugin, yet have distinct meanings. **Do not manually add `dependsOn` between every source set thinking you need to "wire the task graph".**

### Default Hierarchy Template

KMP includes a **default hierarchy template**: based on declared targets, the plugin automatically creates matching intermediate source sets. Example (**not for pasting into the runnable demo** since it adds native targets):

~~~kotlin
kotlin {
    iosArm64()
    iosSimulatorArm64()
    iosX64()
}
~~~

When targets in the same module match the template, the Kotlin plugin creates `iosMain`/`iosTest` to share code across multiple iOS compilations. Adding `macosArm64()`/`watchos...` can also create `appleMain` in the hierarchy.

**You do not need to copy-paste `dependsOn(commonMain)` for every target** when using the default hierarchy. Source sets created by the template do not require physical folders until you actually put source files in them.

### When Customizing Manual `dependsOn`

Low-level **illustrative** example for a native desktop group, not a complete runnable build:

~~~kotlin
kotlin {
    linuxX64()
    mingwX64()
    macosArm64()

    sourceSets {
        val desktopMain by creating {
            dependsOn(commonMain.get())
        }
        linuxX64Main.get().dependsOn(desktopMain)
        mingwX64Main.get().dependsOn(desktopMain)
        macosArm64Main.get().dependsOn(desktopMain)
    }
}
~~~

**Important warning:** adding explicit `dependsOn` edges can cause KMP to **stop applying the default hierarchy template** and emit a warning. When a custom hierarchy is genuinely required, read [Source Set Hierarchy](https://kotlinlang.org/docs/multiplatform/multiplatform-hierarchy.html), configure template options for your version, or opt out intentionally. Never mix half-manual edges with the default template expecting all intermediate source sets to remain created automatically.

Manual hierarchies help when sharing APIs across a target subset not covered by the template, at the cost of a more complex Gradle model; new projects should **prefer the default hierarchy template**.

## 8. Compilations: `main` and `test` per Target

The plugin configures standard compilations:

~~~text
jvm target
  main compilation -> commonMain + jvmMain
  test compilation -> commonTest + jvmTest + relevant main outputs

js target (Node)
  main compilation -> commonMain + jsMain
  test compilation -> commonTest + jsTest + relevant main outputs
~~~

A **compilation** has:
- Compile task and compile dependency files.
- Outputs.
- Compiler options.
- Participating Kotlin source sets.
- Runtime classpath/test runner association if supported by the target.

That is why **`commonMain` does not emit a "common JVM JAR" importable from Java**. Kotlin common metadata may be produced for module metadata, but Java code requires the **JVM variant** compiled from `commonMain + jvmMain`.

Compiler options can be configured at three levels: extension-level defaults, target-level overrides, and compilation/task-level overrides. **Configuration fragment**:

~~~kotlin
kotlin {
    compilerOptions {
        allWarningsAsErrors.set(true)
    }

    jvm {
        compilerOptions {
            // JVM-only compiler settings belong here.
        }
    }
}
~~~

More specific options override higher-level ones. In recent Kotlin Gradle Plugins, prefer `compilerOptions { }`; `kotlinOptions { }` is deprecated in most contexts.

## 9. `expect`/`actual`: Connecting Common APIs to Platform Implementations

`commonMain` cannot call `java.lang.System` or JS `window` directly. When common logic needs a platform-specific value, Kotlin offers `expect`/`actual`:

~~~text
commonMain:
  expect fun platformName(): String

jvmMain:
  actual fun platformName(): String = "JVM"

jsMain:
  actual fun platformName(): String = "JS"
~~~

When Kotlin compiles the JVM target, it pairs common declarations with the JVM actual implementation; when compiling the JS target, it pairs them with the JS actual. **Each target needs a compatible implementation** for every expected declaration used. If `jsMain` is missing `actual`, JS compilation fails.

### Do Not Overuse `expect`/`actual`

If logic can be expressed with interfaces and dependency injection, do not use `expect`/`actual` for every class. Per Kotlin docs, `expect`/`actual` **functions/properties** are well suited for bridging platform APIs; **`expect`/`actual` classes** carry additional maturity/compatibility considerations. Avoid turning your entire domain model into `expect` classes when those classes can live completely in `commonMain`.

The demo below uses a simple **`expect`/`actual` function** to clearly show compilation per target. Core logic `greet(name)` lives in common, while `platformName()` is actualized on JVM and JS.

## 10. Runnable Hands-On Lab: KMP JVM + JS/Node and Java 17 Consumer

The goal is a real repository with **two Gradle projects**:

- `:shared` applies the KMP plugin, declares **`jvm()` and `js { nodejs() }`**, with common code, platform implementations, shared tests, and platform-specific tests.
- `:app` applies the core Gradle `application` plugin, is written in **Java 17**, and imports a Kotlin JVM-facing top-level function from `:shared`. Gradle automatically selects the JVM variant of the KMP project via variant-aware resolution.
- Android/iOS are omitted from the runnable project because they require their respective SDK/Xcode/hosts.
- `jsNodeTest` uses Node.js/Mocha via the Kotlin plugin; the first run may download npm/toolchains from the network.
- All code and build scripts are provided; the only exception is the **Gradle Wrapper binaries/scripts**, which must be generated via `gradle wrapper` or a Gradle-created skeleton (never hand-write a fake wrapper JAR).

### 10.1. Directory Tree

~~~text
kmp-gradle-lab/
├── settings.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
├── shared/
│   ├── build.gradle.kts
│   └── src/
│       ├── commonMain/kotlin/demo/shared/
│       │   ├── Greeting.kt
│       │   └── Platform.kt
│       ├── commonTest/kotlin/demo/shared/
│       │   └── GreetingCommonTest.kt
│       ├── jvmMain/kotlin/demo/shared/
│       │   └── PlatformJvm.kt
│       ├── jvmTest/kotlin/demo/shared/
│       │   └── PlatformJvmTest.kt
│       ├── jsMain/kotlin/demo/shared/
│       │   └── PlatformJs.kt
│       └── jsTest/kotlin/demo/shared/
│           └── PlatformJsTest.kt
└── app/
    ├── build.gradle.kts
    └── src/main/java/demo/app/App.java
~~~

Source directories `commonMain`, `jvmMain`, `jsMain` belong to **module `shared`**. `app`'s Java source goes in standard Gradle Java plugin `src/main/java`, **not** inside `shared/src/jvmMain/java`. Separating modules this way reduces plugin interaction risks between `org.jetbrains.kotlin.multiplatform` and Java ecosystem plugins inside a single module.

### 10.2. `settings.gradle.kts` — Complete File

~~~kotlin
rootProject.name = "kmp-gradle-lab"

include(":shared", ":app")
~~~

The project has two Gradle subprojects. `:shared` is the KMP module; `:app` is the Java 17 application. A root `build.gradle.kts` is not required if there is no root-specific configuration.

### 10.3. `shared/build.gradle.kts` — Complete File

~~~kotlin
plugins {
    kotlin("multiplatform") version "2.4.21"
}

repositories {
    mavenCentral()
}

kotlin {
    // JVM variant selectable by Gradle Java projects.
    jvm()

    // JS variant with Node.js as test execution environment.
    js {
        nodejs()
    }

    // Toolchain for Kotlin/JVM; does not turn JS into JVM.
    jvmToolchain(17)

    sourceSets {
        commonTest.dependencies {
            implementation(kotlin("test"))
        }
    }
}
~~~

Breakdown of each part:

1. `plugins { kotlin("multiplatform") ... }` applies the official plugin to `shared`.
2. `repositories { mavenCentral() }` serves Kotlin stdlib/test dependencies. **Plugin resolution** still needs the Plugin Portal or appropriate `pluginManagement.repositories` in Gradle settings.
3. `jvm()` creates the JVM target and `main`/`test` compilations. Do not also apply `org.jetbrains.kotlin.jvm` in the same `shared` module.
4. `js { nodejs() }` creates the JS target using Node.js. `binaries.executable()` is omitted because this project is a **shared library + tests**, with no JS `main()` application to run via a JS run task.
5. `jvmToolchain(17)` picks JDK 17 for the Kotlin/JVM build toolchain; the Java app uses its own Java 17 toolchain.
6. `commonTest.dependencies { implementation(kotlin("test")) }` supplies the Kotlin test API and picks platform-specific implementations for JVM/JS. **Do not put a JUnit 5 dependency in `commonTest`** because JS does not run JVM/JUnit 5.
7. No explicit `dependsOn` is added here. The KMP default source set hierarchy handles common ↔ target source sets.

**Note on test frameworks:** by default, Kotlin/JVM uses the JUnit 4 variant with bare `kotlin("test")`; Kotlin/JS Node uses Mocha. If your team requires JUnit 5, configure the JVM test run with `useJUnitPlatform()` and matching dependencies as shown in the advanced section, rather than referencing JUnit 5 inside `commonTest`.

### 10.4. `shared/src/commonMain/kotlin/demo/shared/Greeting.kt`

~~~kotlin
package demo.shared

fun greet(name: String): String {
    require(name.isNotBlank()) {
        "name must not be blank"
    }
    return "Hello, " + name + " from " + platformName() + "!"
}
~~~

`greet` uses Kotlin common APIs (`String.isNotBlank`, `require`, string concatenation), so it compiles for both JVM and JS. It calls `platformName`, an expected declaration actualized per target.

### 10.5. `shared/src/commonMain/kotlin/demo/shared/Platform.kt`

~~~kotlin
package demo.shared

expect fun platformName(): String
~~~

Signature-only declaration. `commonMain` does not write the JVM or JS implementation.

### 10.6. `shared/src/jvmMain/kotlin/demo/shared/PlatformJvm.kt`

~~~kotlin
package demo.shared

actual fun platformName(): String = "JVM"
~~~

This is the actual implementation for `jvm()`. The Kotlin/JVM compiler merges it with the common `expect` when generating JVM classes.

### 10.7. `shared/src/jsMain/kotlin/demo/shared/PlatformJs.kt`

~~~kotlin
package demo.shared

actual fun platformName(): String = "JS"
~~~

This is the actual implementation for `js { nodejs() }`. On JS, `platformName()` returns `JS`, not `JVM`.

### 10.8. `shared/src/commonTest/kotlin/demo/shared/GreetingCommonTest.kt`

~~~kotlin
package demo.shared

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith

class GreetingCommonTest {

    @Test
    fun greetUsesThePlatformName() {
        assertEquals(
            "Hello, Ada from " + platformName() + "!",
            greet("Ada")
        )
    }

    @Test
    fun blankNameIsRejected() {
        assertFailsWith<IllegalArgumentException> {
            greet("   ")
        }
    }
}
~~~

Both tests use common `kotlin.test`. When compiled to JVM, they run in the `jvmTest` compilation; when compiled to JS, they participate in the JS Node test run. Do not use `java.lang.System` or `org.junit.jupiter.api.Test` in `commonTest`.

### 10.9. `shared/src/jvmTest/kotlin/demo/shared/PlatformJvmTest.kt`

~~~kotlin
package demo.shared

import kotlin.test.Test
import kotlin.test.assertEquals

class PlatformJvmTest {

    @Test
    fun jvmImplementationIsSelected() {
        assertEquals("JVM", platformName())
    }
}
~~~

This test runs only in `jvmTest` and verifies the JVM actual implementation.

### 10.10. `shared/src/jsTest/kotlin/demo/shared/PlatformJsTest.kt`

~~~kotlin
package demo.shared

import kotlin.test.Test
import kotlin.test.assertEquals

class PlatformJsTest {

    @Test
    fun jsImplementationIsSelected() {
        assertEquals("JS", platformName())
    }
}
~~~

This test runs only in `jsTest`. Kotlin's JS test infrastructure relies on Node.js/Mocha for this target and **does not run JVM JUnit**.

### 10.11. `app/build.gradle.kts` — Complete Java 17 Consumer File

~~~kotlin
plugins {
    application
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    implementation(project(":shared"))
}

application {
    mainClass.set("demo.app.App")
}
~~~

**Key point:** Java `:app` does not apply the KMP plugin. It is a normal **Gradle Java/Application project**. `implementation(project(":shared"))` asks Gradle resolution to select **the matching JVM variant** from the KMP library rather than compiling every target of `:shared`.

The Kotlin/Gradle plugin exports the JVM variant with appropriate Gradle attributes, module metadata, and Kotlin stdlib runtime dependencies. If `:shared` published only JS/native without `jvm()`, a Java consumer would lack a JVM variant and dependency resolution would fail.

### 10.12. `app/src/main/java/demo/app/App.java` — Complete Java 17 File

~~~java
package demo.app;

import demo.shared.GreetingKt;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println(GreetingKt.greet("Java"));
    }
}
~~~

**Why import `GreetingKt`?** On the JVM, top-level Kotlin function `fun greet(...)` in `Greeting.kt` compiles into a Java-callable static method on a facade class named after the file: `GreetingKt`. This is a JVM-specific naming rule and **does not apply to JavaScript/Native**.

If the Kotlin file is renamed, the Java facade name changes; when a stable API for Java consumers is needed, use `@file:JvmName("...")` in the appropriate Kotlin/JVM-facing module/source. In the demo, we keep the filename fixed so the import stays exact.

### 10.13. Creating a Valid Gradle Wrapper

An existing Gradle installation is needed to bootstrap if the Wrapper is not yet present:

~~~bash
gradle wrapper --gradle-version 9.7.0 --distribution-type bin
~~~

Then verify:

~~~bash
./gradlew --version
~~~

In Windows PowerShell:

~~~powershell
.\gradlew.bat --version
~~~

The Wrapper should fetch Gradle 9.7.0. The Kotlin 2.4.21 compatibility guide lists support up to Gradle 9.7.0; using a newer unlisted version is **an upgrade decision requiring testing**, not an arbitrary swap. If a global `gradle` binary is unavailable, use an official Gradle installation or a project skeleton created with the matching Wrapper.

Never hand-write `gradle-wrapper.jar`. Commit `gradlew`, `gradlew.bat`, `gradle/wrapper/gradle-wrapper.jar`, and `gradle/wrapper/gradle-wrapper.properties` after generating them from a trusted source. On Linux, ensure the executable bit on `gradlew` is committed in Git.

### 10.14. Running Tests and the Java Application

Linux/macOS:

~~~bash
./gradlew :shared:jvmTest :shared:jsNodeTest --console=plain
./gradlew :app:run --console=plain
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat :shared:jvmTest :shared:jsNodeTest --console=plain
.\gradlew.bat :app:run --console=plain
~~~

**Exact stdout of the Java program from `App.main`:**

~~~text
Hello, Java from JVM!
~~~

Gradle may print task logs, dependency downloads, and `BUILD SUCCESSFUL` before or after the Java output. Only the line above is the Java program's stdout, not the entire terminal output.

In the test run, the following assertions are expected to PASS:
- `GreetingCommonTest.greetUsesThePlatformName` on JVM and JS.
- `GreetingCommonTest.blankNameIsRejected` on JVM and JS.
- `PlatformJvmTest.jvmImplementationIsSelected` on JVM.
- `PlatformJsTest.jsImplementationIsSelected` on Node.js.

Task outcomes may be `SUCCESS`, `UP-TO-DATE`, or `FROM-CACHE` depending on build/cache state; **do not fabricate download counts or fixed task counts**. The Kotlin/JS plugin may download the Node toolchain/npm test runners on the first run, requiring network access and a permissive environment.

### 10.15. Running Lifecycles / Inspecting Tasks

~~~bash
./gradlew :shared:tasks --all
./gradlew :shared:check
./gradlew :app:build
./gradlew :app:run --quiet
~~~

`:shared:check` typically aggregates test runs for configured targets and test environments; a target that cannot run on the host or lacks a configured test runner may behave differently. In the demo, `jvm` and `js nodejs` work on Windows/macOS/Linux when JDK/Node tooling and network are properly configured.

When adding iOS targets, do not assume a Linux runner can execute iOS simulator tests. This lesson does not force Android/iOS tasks into baseline CI on unsupported hosts.

### 10.16. Impact When Editing Sources

| Change | Which Compiles/Tests Are Affected? |
| --- | --- |
| Edit `commonMain/Greeting.kt` | Both JVM and JS compilations using common code must update per Gradle fingerprint |
| Edit `jvmMain/PlatformJvm.kt` | JVM variant changes; JS code does not reference the JVM file |
| Edit `jsMain/PlatformJs.kt` | JS variant changes; JVM variant does not depend on the JS implementation |
| Edit `commonTest/GreetingCommonTest.kt` | JVM/JS test compilations using shared tests are affected |
| Edit `jvmTest/PlatformJvmTest.kt` | JVM test compilation; not JS test code |
| Edit `app/src/main/java/demo/app/App.java` | Java app compilation; KMP `shared` sources are unchanged |
| Change KMP plugin version | Plugin task implementations/compiler/metadata can invalidate broadly |

This describes **impact direction along the dependency graph**, not a guarantee that Gradle runs only one task in every environment. Compiler caches, Build Cache, toolchain changes, and Gradle task implementation hashes determine the exact outcome.

## 11. Why Does the Java Application Receive the JVM Variant Instead of JS?

Gradle performs **variant-aware dependency resolution**. When Java `:app` requests `implementation(project(":shared"))`, it needs a **library variant** usable on the JVM. The KMP plugin configures appropriate attributes/capabilities/artifacts for each target.

Model:

~~~text
:shared KMP project
  common metadata (holds common/source-set/module info)
  JVM target variant --> JAR/class files, JVM runtime deps
  JS target variant  --> JS artifacts, JS/npm deps

:app Java project
  compile/runtime classpath requests a JVM-compatible variant
                  |
                  v
              :shared JVM
                  |
                  v
          demo.shared.GreetingKt
~~~

If Gradle cannot find a matching variant, it fails with an error like **"No matching variant ..."** listing consumer requirements and producer attributes. It does not mean "Gradle doesn't understand Kotlin"; read the attributes, JVM target compatibility, plugin version, and dependency wiring.

**Do not manually copy `shared/build/libs/*.jar` into `app/libs` as a default workaround.** Doing so loses producer task dependencies, Gradle Module Metadata, and transitive dependency resolution. `implementation(project(":shared"))` is the right contract between modules.

### Root KMP Publication and Platform Publications

When using `maven-publish`, the KMP plugin can create:
- **Root `kotlinMultiplatform` publication**: metadata entry point, e.g. `group:artifact:version`, not a single JAR running on every platform.
- **Target-specific publications**: e.g. `group:artifact-jvm:version`, `group:artifact-js:version`, and matching native variants.
- Gradle Module Metadata so Gradle/Kotlin consumers select the right artifact by platform/source-set usage.

Do not manually publish a `:shared:jvm` JAR and call it the "KMP root artifact". When publishing a KMP module, root metadata and targets must be published **together**; omitting an artifact referenced by metadata breaks downstream consumers.

## 12. Dependencies: `commonMain` vs `jvmMain`/`jsMain`

If a library genuinely provides multiplatform variants for the platforms you need, add it in `commonMain`:

~~~kotlin
kotlin {
    sourceSets {
        commonMain.dependencies {
            implementation(
                "org.jetbrains.kotlinx:kotlinx-coroutines-core:1.11.0"
            )
        }
    }
}
~~~

This is an **illustrative snippet** for a KMP library with Coroutines whose version must be checked against the compatibility matrix; it is not part of the runnable demo, which uses only the Kotlin standard library. `commonMain` must not add a JVM-only library to a common API if a JS consumer also needs to compile.

For a JVM-specific library:

~~~kotlin
kotlin {
    sourceSets {
        jvmMain.dependencies {
            implementation("com.google.guava:guava:33.5.0-jre")
        }
    }
}
~~~

This is a source-set dependency snippet, not required by the demo and not callable from `commonMain`. Guava is a JVM dependency; if you want shared functionality, wrap it behind an interface/`expect`/`actual`, put Guava calls in `jvmMain`, and supply another JS implementation.

For a Kotlin/JS npm-only library:

~~~kotlin
kotlin {
    sourceSets {
        jsMain.dependencies {
            implementation(npm("left-pad", "1.3.0"))
        }
    }
}
~~~

This is an **illustrative JS-only dependency snippet**; do not copy it into `commonMain` or the JVM classpath. The npm package/version illustrates the syntax rule; since no code uses it, it need not be added to the runnable build.

### Distinguishing `api` and `implementation`

In the source-set dependency DSL:
- `api(...)` is for dependencies exposed as part of the library's public API.
- `implementation(...)` is for internal implementation details, not exposed on consumers' compile APIs.
- `compileOnly(...)` is compile-time only in supported source sets/targets.
- `runtimeOnly(...)` is runtime-only for the corresponding backend.

Choosing `api` does not make a JVM-only dependency multiplatform; Gradle/KMP still requires matching variants and source-set API constraints.

## 13. Tests: `commonTest` Does Not Mean Running Once

Files in `commonTest` are **compiled and executed per target test run**. A single test function in `commonTest` can run twice: once via the JVM test task and once via the JS Node test task. This is valuable because the same contract can hit bugs on only one backend.

~~~text
commonTest (kotlin.test)
     /                 \
jvmTest compilation  jsTest compilation
     |                 |
 JUnit 4 default       Mocha on Node
     |                 |
 :shared:jvmTest      :shared:jsNodeTest
~~~

Per Kotlin docs, using `kotlin("test")` on JVM defaults to JUnit 4; to use JUnit 5:

~~~kotlin
kotlin {
    jvm {
        testRuns["test"].executionTask.configure {
            useJUnitPlatform()
        }
    }
    sourceSets {
        commonTest.dependencies {
            implementation(kotlin("test"))
        }
    }
}
~~~

This is an **alternative/additional configuration fragment**, not an independent runnable project. When switching frameworks, verify the matching runtime engine/launcher dependencies for your Kotlin compiler/plugin version; explicit `kotlin("test-junit5")` or JUnit Platform Launcher may be needed depending on Gradle test setup. **Do not call `useJUnitPlatform()` inside `commonTest`**, because `commonTest` is not a Gradle JVM `Test` task and JS does not use JUnit Platform.

### Do Not Leak Test Frameworks into Business Code

`kotlin.test` belongs in tests (`commonTest`), not `commonMain`. Putting `org.junit.jupiter.api.Test` in `commonTest` of a JVM+JS module will break JS compilation because JUnit is JVM-only. When JVM-only assertions or test libraries (Mockito, Testcontainers) are needed, place them in `jvmTest`.

### Browser Testing Differs from Node

KMP `js { browser() }` requires a browser test runner (legacy Karma or newer DSL with maturity constraints in Kotlin 2.4 docs). KMP `js { nodejs() }` uses Node.js/Mocha. Do not assume a laptop or CI has Chrome/Playwright installed just because Node is present. The demo chooses Node to avoid browser-specific dependencies.

## 14. Organizing Code Across Common and Platform to Avoid Duplication

Choose a source set using these questions:

1. **Can it be implemented purely with Kotlin common stdlib?** → `commonMain`.
2. **Does it need a system API from JVM, Android, or Native?** → platform-specific source set.
3. **Do multiple Apple targets share the API while JS/JVM do not?** → intermediate `appleMain`/`iosMain` if generated by the hierarchy.
4. **Does the common contract need a platform feature?** → interface/DI or `expect`/`actual`.
5. **Is it a shared test?** → `commonTest`; platform-only test → `targetTest`.

For example, validation logic checking email text can live in `commonMain`. Code accessing `java.nio.file.Path` must live in `jvmMain`. On JS, Node file handling uses separate APIs; if the common contract needs storage, design a `Storage` interface with implementations per target, or expected declarations.

**Do not create a single shared folder and manually add the same files to both JVM and JS compilations** when KMP already provides `commonMain`; doing so loses common API/metadata analysis and duplicates code.

## 15. Android in KMP: Which Plugin Creates the Android Target?

This section is separated because **AGP 9.x changes the Android integration model**. The KMP plugin is not a replacement for the Android SDK/AGP.

**An Android logic-sharing module (KMP library)** with AGP 9 targets:
- `org.jetbrains.kotlin.multiplatform` from JetBrains.
- `com.android.kotlin.multiplatform.library` from the Android Gradle Plugin.

**Illustrative** fragment requiring a compatible Android SDK/AGP version and real `namespace`/`compileSdk`, not runnable if pasted into the Java+JS demo:

~~~kotlin
plugins {
    id("org.jetbrains.kotlin.multiplatform") version "2.4.21"
    id("com.android.kotlin.multiplatform.library") version "9.3.1"
}

kotlin {
    androidLibrary {
        namespace = "demo.shared.android"
        compileSdk = 36
        minSdk = 24
    }
}
~~~

**AGP/SDK versions in the fragment only illustrate structure and must be verified against your Android tooling installation and project constraints**; do not treat the example as a template guaranteed for every Android Studio/JDK setup. The Kotlin compatibility guide lists AGP support for 2.4.20–2.4.21 up to 9.3.1; upgrading AGP beyond that range requires checking newer guides.

### Distinguishing Legacy Android DSL

Older projects use `androidTarget()` together with `com.android.library` or `com.android.application` inside the shared module. In AGP 9+, Kotlin docs point toward the new Android-KMP library plugin. **Do not mechanically mix `androidTarget()` and `androidLibrary { }`** or apply multiple Android plugins in the same shared module; consult the [AGP 9 migration guide](https://kotlinlang.org/docs/multiplatform/multiplatform-project-agp-9-migration.html).

When an **Android application entry point** exists, architecture typically splits:
- `:shared` KMP library, Android target via the Android-KMP library plugin.
- `:androidApp` Android application plugin for UI/manifest/signing/distribution.
- `androidApp` depends on `project(":shared")` and Gradle selects the matching Android variant.

The goal is **not to make one KMP shared module also act as the Android app entry point** when AGP/plugin versions forbid it.

## 16. iOS/Apple Targets: Gradle Declares Them, Yet Xcode/Host Are Still Needed

Common KMP native targets:

~~~kotlin
kotlin {
    iosArm64()
    iosSimulatorArm64()
    iosX64()
}
~~~

This is an **extension fragment**; do not paste it into the runnable demo without Xcode/Apple development requirements. Native targets may support cross-compiling certain `.klib` libraries on multiple hosts, but **building/testing final iOS apps/frameworks with interop, CocoaPods, or simulator execution** normally requires **macOS + Xcode**. Kotlin/Native target availability also depends on host, binary type, and plugin versions.

### Framework for Swift

A KMP shared module consumed by an iOS app can configure framework binaries, for example:

~~~kotlin
kotlin {
    iosArm64()
    iosSimulatorArm64()

    listOf(
        iosArm64(),
        iosSimulatorArm64()
    ).forEach { target ->
        target.binaries.framework {
            baseName = "SharedKit"
            isStatic = true
        }
    }
}
~~~

**Note:** this is a **framework configuration snippet** for a Gradle KMP module, not a complete file. Do not duplicate `iosArm64()` declarations both above and inside the list in the same file; use **one way to register targets**. The snippet is written descriptively to show configuring frameworks per target, whereas real code should capture target providers/instances once, check DSL docs for your plugin version, and verify host/Xcode. Use official Kotlin iOS templates when real runnable iOS integration is needed.

Do not assume **KMP target = self-contained artifact ready to install and run an iOS app**. A Kotlin/Native framework is only a binary consumed by the iOS application; building, signing, and testing remain in the Apple toolchain.

## 17. Kotlin/JS and Kotlin/Wasm: Both Web, Different Backends

With the KMP plugin, you can declare:

~~~kotlin
kotlin {
    js {
        browser()
        binaries.executable()
    }
}
~~~

Or:

~~~kotlin
kotlin {
    wasmJs {
        browser()
        binaries.executable()
    }
}
~~~

**These are two configuration fragments for different projects, not the same JS target.** Prerequisites for browser test runners/webpack/dev servers/runtime support differ. Kotlin/JS compiles to JavaScript; Kotlin/Wasm compiles to WebAssembly. A native JS dependency does not automatically become a Wasm-compatible dependency.

The demo uses `js { nodejs() }` for **library tests**, omitting `binaries.executable()` and JS `main()` because the goal is shared source sets/targets and a Java consumer. If you want an executable Node application, create `src/jsMain/kotlin/.../Main.kt` with `fun main()` and enable `binaries.executable()`; use `jsNodeDevelopmentRun` per Kotlin docs while verifying Node dependencies/setup.

### Current Browser Test Frameworks

Per Kotlin 2.4 docs, the Karma test runner is legacy/deprecated (no planned fixes), while the new browser test DSL remains Experimental and requires opt-in. **Do not claim every KMP 2.4 browser test runs automatically on an installed Chrome**; CI needs browser dependencies and runner configuration. Node/Mocha is simpler for backend-neutral exercises.

## 18. Gradle Tasks Generated from the Target Model

The Kotlin plugin registers tasks based on target name, compilation, and execution environment. Some task names in the demo:

| Task | Role |
| --- | --- |
| `:shared:compileKotlinJvm` | Compiles Kotlin `common`+`jvmMain` into JVM output |
| `:shared:compileTestKotlinJvm` | Compiles JVM test code/`commonTest` |
| `:shared:jvmTest` | Runs JVM tests via Gradle `Test` infrastructure |
| `:shared:compileKotlinJs` | Compiles Kotlin `common`+`jsMain` to JS IR/backend |
| `:shared:jsNodeTest` | Runs JS tests in Node.js |
| `:shared:check` | Aggregates verification for configured KMP targets |
| `:shared:tasks --all` | Lists tasks registered by plugins (CLI, not a build artifact) |
| `:app:compileJava` | Compiles Java sources, selecting `:shared`'s JVM variant |
| `:app:run` | Runs the Java main class on the JVM runtime classpath |
| `:app:build` | Java application lifecycle build |

**KMP task names can vary with plugin version, target name, compilation, and JS runner mode.** Before automating an uncommon task, run `./gradlew :shared:tasks --all` to confirm exact names. With multiple host targets, `check` may pull in more test binaries/compilers than expected. When naming a target differently from the default, task and source set names change accordingly.

### Task Graph Is Not the Target Hierarchy

For example, `:app:run` consumes `:shared`'s JVM variant:
- Gradle resolution picks the JVM producer variant.
- The task graph ensures JVM classes/JAR/dependencies are built before Java `run` needs them.
- The Java app does not automatically invoke JS compilation or JS test tasks unless another dependency links them.

Conversely, `:shared:check` can execute both JVM and JS test tasks for the shared module. Do not use `:app:run` to claim "we tested the KMP JS target" merely because `:shared` declares `js()`.

## 19. Should You Add Java Sources Directly to a KMP Module?

Kotlin Multiplatform `jvm()` supports Java/JVM interop, yet Gradle/Kotlin docs note compatibility constraints when mixing Java ecosystem plugins inside **the same KMP module**. Older APIs like `withJava()`/legacy `jvmWithJava` have their own migration history and are not universal across all Gradle/plugin versions.

**Safe architecture chosen by the demo:**
- KMP module `:shared` holds common + JVM + JS Kotlin.
- Separate Java 17 application `:app` applies `application`/Java plugins.
- `:app` depends on `project(":shared")` to consume the JVM variant.

If `.java` sources are genuinely required inside KMP `jvmMain`, read the [KMP Compatibility Guide](https://kotlinlang.org/docs/multiplatform/multiplatform-compatibility-guide.html) and the Java source-set instructions for your pinned Kotlin version; configure Java compile tasks/source directories properly rather than assuming `src/main/java` from the Java plugin is automatically recognized by KMP `jvm()`.

### Java 17 Interop Has Platform Limits

The Java app can call top-level Kotlin `greet` via `GreetingKt`. That works **only with the JVM variant**; Java cannot call `JS` artifacts. Kotlin nullability, default arguments, `suspend` functions, and unsigned types have JVM-facing API shapes; if a public library serves Java callers, review ABI/interoperability and consider wrapper APIs or JVM-specific annotations.

## 20. Publishing a KMP Library: Root Metadata and Target-Specific Artifacts

Add Gradle's `maven-publish` plugin to `shared` when you actually intend to publish a library:

~~~kotlin
plugins {
    kotlin("multiplatform") version "2.4.21"
    id("maven-publish")
}

group = "dev.learning"
version = "1.0.0"
~~~

This is a **replacement fragment for the plugin/group/version block** of the `shared` project, without configuring a remote repository yet. In many KMP library projects, `maven-publish` creates publications including:
- Root `kotlinMultiplatform` module, serving as the metadata entry point.
- JVM artifact/publication.
- JS artifact/publication.
- Native publications for targets buildable/publishable on the host.
- Android publication requiring dedicated configuration per the Android Gradle library plugin.

For Maven Local, after proper configuration and compatible plugins:

~~~bash
./gradlew :shared:publishToMavenLocal
~~~

This **command applies to a build that added `maven-publish`**, not the default runnable demo (which omits the publish plugin). Do not upload to Maven Central/GitHub Packages merely to study the task model.

### Do Not Publish the Root Publication Alone

Root metadata references target artifacts. Publishing only the `kotlinMultiplatform` root without JVM/JS target publications leaves consumers unable to locate variants. For remote publishing, use the all-publications umbrella task/repository and verify target/host support. Never publish the same coordinate/version simultaneously from multiple hosts if the repository rejects duplicates.

### Why Gradle Module Metadata Matters

A single KMP coordinate can supply multiple variants; Gradle Module Metadata stores platform attributes and source-set metadata so consumers select the right artifact. Standard Maven POMs struggle to express this structure fully, which is why KMP publications rely on dedicated module metadata.

**Do not collapse a KMP module into a "single JAR" and lose JS/native variants** unless your actual goal is JVM-only. If you only need JVM, `org.jetbrains.kotlin.jvm` is simpler.

## 21. Version Catalogs and Managing KMP Plugins in Large Repositories

Replacing literal versions with `gradle/libs.versions.toml` provides centralized management:

~~~toml
[versions]
kotlin = "2.4.21"

[plugins]
kotlin-multiplatform = {
    id = "org.jetbrains.kotlin.multiplatform",
    version.ref = "kotlin"
}
~~~

And in `shared/build.gradle.kts`:

~~~kotlin
plugins {
    alias(libs.plugins.kotlin.multiplatform)
}
~~~

This is a **replacement configuration fragment** for the demo's `plugins` block; do not paste it alongside the version literal. The version catalog generates typed accessor `libs.plugins.kotlin.multiplatform` from alias `kotlin-multiplatform`. If the root build uses `apply false` alongside an included build, note that **version catalogs are not automatically exposed inside every included build/`buildSrc`**; configure or import catalogs separately per Gradle docs.

In multi-project KMP builds, keeping the Kotlin plugin version consistent prevents plugin classloader/resolution conflicts. Still, **never upgrade Kotlin just for a new API while forgetting to check the Gradle/AGP/Xcode compatibility matrix**.

## 22. Android/iOS UI Applications Are Not Just the KMP Plugin

In a real application:
- The KMP plugin builds the **shared code module** and variants.
- The Android Gradle Plugin builds the **Android application** or Android-specific library/target integration.
- Xcode/Swift Package Manager/Apple projects manage iOS app packaging/signing.
- Compose Multiplatform (if chosen) adds UI/compiler/runtime tooling.
- The Java Application plugin can build JVM backend/desktop processes if the app is Java.

A multi-platform layout can look like:

~~~text
Gradle root
  :sharedLogic [org.jetbrains.kotlin.multiplatform]
    - commonMain
    - androidMain / iosMain / jvmMain / jsMain ...
    - platform publications/frameworks
  :androidApp  [Android application plugin]
  :desktopApp  [JVM Application plugin]
  :webApp      [Kotlin/JS/Wasm toolchain]
  :server      [Kotlin/JVM or Java plugin]

Xcode workspace (iOS)
  iosApp -> uses shared Kotlin/Native framework
~~~

Each app entry-point module owns its runtime and deployment responsibilities. **The KMP plugin does not replace every application/publishing plugin**. The demo intentionally uses a Java JVM consumer to emphasize Gradle variants and interoperability without requiring Android/iOS toolchains to learn KMP concepts.

## 23. When Should You Not Use Kotlin Multiplatform?

KMP pays off when:
- Significant logic needs sharing across JVM/Android/iOS/JS/native.
- The team accepts the KMP toolchain/compiler/test matrix.
- Key third-party libraries provide KMP variants or can be wrapped behind platform APIs.
- CI has appropriate runners/SDKs/toolchains for the targets actually needed.
- Release workflows account for variant metadata and compatibility.

KMP may not be optimal if:
- You are only building a Java backend/JVM service with no other targets → use `java`/`org.jetbrains.kotlin.jvm`.
- You only want a TypeScript web frontend with no shared Kotlin logic → KMP adds unnecessary complexity.
- The project depends heavily on JVM-only libraries without KMP equivalents on JS/native → refactoring/`expect`-`actual` cost is high.
- You have no macOS/Xcode runner yet require iOS tests/`cinterop` pipelines → you cannot guarantee full-platform CI execution.
- Build toolchains and the plugin ecosystem lack required release compatibility.

**KMP is an architectural decision for source reuse**, not a mandatory default for every Kotlin or Gradle project.

## 24. Diagnosing Gradle Sync and Compilation

| Symptom | Common Cause | How to Verify |
| --- | --- | --- |
| `Unresolved reference: kotlin` in `plugins` DSL | Gradle Kotlin DSL context/plugin resolution error | Check `build.gradle.kts`, Plugin Portal, Wrapper |
| `Plugin not found` | Wrong plugin ID/version/repository | `org.jetbrains.kotlin.multiplatform` and `pluginManagement.repositories` |
| Kotlin 2.4.21 with Gradle 9.9 shows strange errors | Combo exceeds published support range | Downgrade Wrapper to documented compatible Gradle 9.7.0 or wait for updated guide |
| `jvmMain`/`jsMain` missing in IDE | Targets undeclared or stale Gradle Sync | `kotlin { jvm(); js { nodejs() } }`, Reload Gradle |
| `Unresolved reference: java.time` in `commonMain` | Common code uses JVM-only API | Move to `jvmMain` or use `expect`/`actual`/interface |
| `Expected declaration ... has no actual` | Missing `actual` in a target | Add matching package/signature in `jsMain`/`jvmMain` |
| `Actual ... has no corresponding expect` | Mismatched package/name/type/scope | Compare exact `expect`/`actual` declarations, hierarchy |
| JVM tests pass, JS tests fail | JS actual/library API behaves differently | Check `jsNodeTest` logs, JS runtime/deps |
| `No matching variant` when Java app uses `:shared` | Missing `jvm` target / attribute mismatch | `jvm()`, `:app:dependencies`, JVM toolchain |
| `Could not resolve kotlin-stdlib` | Maven repo/offline/proxy | `repositories { mavenCentral() }`, network, cache |
| `Could not resolve Kotlin plugin` | Plugin repository/version | `pluginManagement`, connectivity |
| `Task jsNodeTest not found` | JS Node target undeclared or version/task naming differs | `:shared:tasks --all` |
| Node download/npm fails | Network/registry, certificates, Node install limits | JS setup logs, proxy/CI mirror |
| Browser tests fail missing Chrome | Browser runner toolchain unconfigured | Browser test DSL/Karma/Playwright config |
| JUnit Platform not found | Confused JUnit 5 with default KMP JVM `kotlin.test` | JVM `testRuns` configuration and dependencies |
| JS code cannot see JVM-only lib | Dependency in `jvmMain`, no JS variant | Use multiplatform lib or JS-specific implementation |
| Default hierarchy warning | Manual `dependsOn` edges disable template | Remove unneeded edges or design hierarchy intentionally |
| `iosMain` not created | Matching set of iOS targets absent | Check Kotlin default hierarchy conditions |
| iOS tasks fail on Linux | Final Apple artifacts/simulator require macOS/Xcode | Run on macOS CI; distinguish `.klib` cross-compile |
| Android target DSL unrecognized | AGP/KGP mismatch or legacy Android plugin | Android-KMP plugin + compat matrix/migration guide |
| `withJava()` deprecation/compatibility | Legacy Java plugin integration | Use separate Java consumer module or dedicated guide |
| IDE Java cannot import `GreetingKt` | IDE hasn't imported JVM variant or filename differs | `:shared:compileKotlinJvm`, `:app:compileJava`, Gradle sync |
| Java app runtime `NoClassDefFoundError` Kotlin | Runtime classpath hand-built incorrectly | Use `implementation(project(":shared"))`, Gradle `run` |
| KMP publishing missing JS artifact | Only root/JVM target published | Publish all publications, verify module metadata |
| Build too heavy | Unneeded targets declared, JS/native toolchains | Declare only needed targets, adjust CI matrix |

### Practical Investigation Commands

~~~bash
./gradlew --version
./gradlew :shared:tasks --all
./gradlew :shared:compileKotlinJvm --info
./gradlew :shared:jvmTest --info
./gradlew :shared:jsNodeTest --info
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew :app:dependencyInsight \
  --configuration runtimeClasspath \
  --dependency kotlin-stdlib
~~~

Bash uses `\` for line continuation; PowerShell can place each command on one line. With multiple platforms, do not rely on bare `./gradlew build` to tell whether every target was tested—check the task graph of target-specific verification tasks.

## 25. KMP Gradle Task Graph and Incremental Build / Cache

Because the Kotlin plugin is a Gradle plugin, it leverages task input/output tracking, configuration avoidance, and build cache mechanisms. However:
- Each target has its own compiler backend and outputs.
- Changing `commonMain` can invalidate multiple target compilations.
- Changing platform-only sources usually affects only that target.
- Kotlin/JS npm/yarn dependencies and Node toolchains have their own caches; do not confuse them with JVM classpath caches.
- Kotlin/Native compilation/linking is affected by Xcode/host/ABI.
- Changing the KMP Gradle plugin version can alter task implementations/metadata/outputs.
- Configuration Cache compatibility must be verified per Gradle/Kotlin plugin version and custom build logic.

**Do not place outputs of custom Kotlin generators for JVM and JS in the same directory expecting Gradle to stay cacheable.** Give each producer task its own output directory and wire its output `Provider` to the consuming compilation properly.

With `--build-cache`:
~~~bash
./gradlew :shared:jvmTest --build-cache
~~~
it can only reuse **cacheable tasks** with matching inputs/implementations. There is no guarantee every KMP task is `FROM-CACHE`. With `--configuration-cache`:
~~~bash
./gradlew :shared:jvmTest --configuration-cache
~~~
that reuses configuration state, not compilation outputs. Verify Gradle/KMP compatibility before enabling it in CI.

## 26. Basic CI for JVM and JS/Node Targets

Illustrative GitHub Actions workflow for the exact `shared` + `app` demo using the committed Wrapper 9.7.0:

~~~yaml
name: KMP Gradle CI

on:
  push:
    branches: [main]
  pull_request:
    branches: [main]

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-24.04

    steps:
      - uses: actions/checkout@v7

      - uses: actions/setup-java@v6
        with:
          distribution: temurin
          java-version: '17'

      - uses: gradle/actions/setup-gradle@v6
        with:
          cache-provider: basic
          cache-read-only: ${{ github.event_name == 'pull_request' }}

      - name: Ensure Gradle Wrapper executable
        run: chmod +x ./gradlew

      - name: Run KMP JVM and Node tests
        run: |
          ./gradlew :shared:jvmTest :shared:jsNodeTest \
            --no-daemon --stacktrace

      - name: Verify Java consumer
        run: ./gradlew :app:build --no-daemon

      - name: Save JVM test reports
        if: ${{ always() }}
        uses: actions/upload-artifact@v7
        with:
          name: kmp-test-reports
          path: |
            shared/build/reports/tests/
            shared/build/test-results/
          if-no-files-found: ignore
~~~

**This is a complete YAML workflow** for targets that do not require the Android SDK or Xcode. JS Node tests may download Node/npm runners on the first run; CI needs network or mirror access in isolated environments. Action versions reflect documentation checked in November 2026; in production, pin verified SHAs / Actions dependency lockfiles per policy.

Do not confuse a GitHub Actions **Ubuntu** runner with testing a native iOS target—running the iOS simulator requires macOS/Xcode. When expanding the target matrix, distinguish:
- **Compile coverage** of platforms/variants.
- **Executable test coverage** actually run on a compatible host.
- **Publishing verification** / metadata integrity.

Never describe a passing Ubuntu Java+Node job as "all KMP platforms tested".

## 27. Workflow for Choosing Targets and Source Sets When Starting a Project

1. Identify the platforms you actually must **ship** (JVM, JS, Android, iOS, ...); do not declare every target just to look cross-platform.
2. Check the Kotlin KMP/Gradle/AGP/Xcode compatibility matrix before pinning versions.
3. Create the `shared` module with the Kotlin Multiplatform plugin.
4. Declare the required targets and test environments.
5. Keep business rules and portable models in `commonMain`.
6. Put Java/Android/JS/Native APIs in target-specific source sets.
7. Use the default hierarchy template for matching target groups.
8. Write manual `dependsOn` hierarchies only with clear justification and test source visibility.
9. Add multiplatform dependencies to `commonMain`, platform-specific dependencies to the right source set.
10. Write `commonTest` to verify the contract across every target.
11. Write `platformTest` for platform-specific APIs/behavior.
12. Create separate app entry modules, connecting project dependencies via Gradle's variant-aware model.
13. Build and test each target on a compatible host.
14. If publishing a library, verify root KMP metadata alongside target artifacts.
15. Measure CI performance/Build Cache and verify artifact consistency before release.

### Key Design Questions

- Are you sharing **logic** or also **UI**? KMP logic does not require Compose.
- Which APIs are genuinely available across all targets?
- Do plugins and dependencies support the target Kotlin version?
- Do you need JVM interop with Java 17? Should the Java consumer be a separate module?
- Do you have CI runners to test iOS/native?
- Do you need published external artifacts, or only an in-repo project dependency?
- Is one `shared` module enough, or should you split `sharedLogic`/`sharedUI`/server?

## 28. Practice Exercises

### Exercise A — Reading the Target and Source Set Graph

In the demo, answer:
- Where does shared Kotlin code live?
- Where does the JVM actual implementation live?
- Where does the JS actual implementation live?
- When running `:app:run`, which variant of `:shared` does Gradle select?

**Guided answer:** `commonMain` holds `greet` and the expected declaration; `jvmMain` actual is JVM, `jsMain` actual is JS; the Java `app` needs the JVM variant.

### Exercise B — Changing Common Code and Observing Impact

Change the return line in `Greeting.kt` to:

~~~kotlin
return "Welcome, " + name + " from " + platformName() + "!"
~~~

Run `:shared:jvmTest :shared:jsNodeTest`. Shared test `greetUsesThePlatformName` will FAIL because expected still says `Hello`. Update the expectation in `commonTest` to match the new requirement and rerun. This exercise shows **a single `commonMain` change affects both JVM and JS**.

Never merge a change that fails tests. Never use `-x test` to "fix" a common API change.

### Exercise C — Deleting the JS Actual to Reproduce a Compiler Error

Temporarily delete/rename `shared/src/jsMain/kotlin/demo/shared/PlatformJs.kt` on a practice branch, then run:

~~~bash
./gradlew :shared:jsNodeTest
~~~

JS compilation requires an `actual` for `expect fun platformName()`, so it reports a missing `actual` or matching compiler error for your compiler version. Restore the file and rerun. JVM tests may still pass because the JVM actual did not change.

### Exercise D — Testing Java Interop

In `App.java`, change:

~~~java
System.out.println(GreetingKt.greet("Java"));
~~~

to:

~~~java
System.out.println(GreetingKt.greet("Gradle"));
~~~

Run `./gradlew :app:run --quiet`. **New exact Java stdout**:

~~~text
Hello, Gradle from JVM!
~~~

Explain why, even though the KMP module has a JS target, the Java app still picks the JVM variant and never sees `platformName()=="JS"`.

### Exercise E — Placing a Dependency in the Wrong Source Set

Try adding `import java.time.LocalDate` or a JVM-only dependency to `commonMain` and using that JVM API in common code. Run `:shared:jsNodeTest` and observe the compile error. Fix it by moving Java API usage to `jvmMain`; if common code needs the result, add `expect`/`actual` or an interface.

### Exercise F — Using the Default Hierarchy Template

On a **separate branch/project with an appropriate Apple toolchain**, add `iosArm64()` and `iosSimulatorArm64()`, and inspect the generated `iosMain` source set and IDE import model. **You do not have to build/run the iOS simulator on Windows/Linux**; distinguish Gradle model configuration from native executable tests.

## 29. Self-Check Questions

**1. What is the full KMP plugin ID?** `org.jetbrains.kotlin.multiplatform`; Kotlin DSL alias `kotlin("multiplatform")`.

**2. What does `jvm()` create?** A JVM target and corresponding compilations/tasks/variants, not just a folder.

**3. Can `commonMain` import `java.time.LocalDate` in a JVM+JS module?** No; JS lacks JVM Java APIs.

**4. Is `commonMain` a single JVM artifact callable from Java?** No; a Java consumer needs the JVM variant compiled from `common`+`jvmMain`.

**5. Can `jvmMain` access `commonMain` code?** Yes, via the source-set hierarchy; conversely `commonMain` cannot use JVM-only APIs.

**6. Is `dependsOn` between source sets equivalent to `tasks.dependsOn`?** No; it describes the source-set hierarchy/code visibility, not task graph execution order.

**7. Why is the default hierarchy template useful?** Automatically creates intermediate source sets matching targets, avoiding manual copy-pasted edges.

**8. What warning can manual `dependsOn` cause?** It can disable the default template; design custom hierarchies intentionally.

**9. What is `expect`/`actual` used for?** Declares a common contract and provides platform-specific implementations per target.

**10. Why does Java `App.java` import `GreetingKt`?** Top-level `fun greet` in Kotlin file `Greeting.kt` gets a JVM static facade named `GreetingKt` by naming convention.

**11. How many times does `commonTest` with `kotlin("test")` run?** Once per executed target test run; the JVM+JS demo runs shared tests in both environments.

**12. Which test framework does KMP JVM `kotlin("test")` use by default?** Per Kotlin docs, the JUnit 4 variant; JUnit 5 can be chosen with matching configuration.

**13. Which framework do Node.js JS tests use?** The Kotlin/JS Node target supports Mocha by default.

**14. Should JUnit Jupiter be put in `commonTest` of a JS+JVM module?** No; JUnit is JVM-only.

**15. Does Gradle `:app`'s dependency receive the JVM or JS artifact of `:shared`?** The JVM variant, because a Java application requires a JVM-compatible library.

**16. Are `js { nodejs() }` and `wasmJs { nodejs() }` equivalent?** No; their compiler backends and artifacts differ.

**17. Why doesn't KMP replace the Android Gradle Plugin?** Android SDK/app/library tooling and target integration are handled by the Android Gradle plugin.

**18. What is the new AGP 9 KMP library plugin ID?** `com.android.kotlin.multiplatform.library`; configure per Android-KMP docs.

**19. Can iOS simulator tests run on Linux just by declaring `iosSimulatorArm64()`?** No; a matching host/Xcode/runtime is needed.

**20. Why is publishing only KMP root metadata insufficient?** Consumers also need the platform-specific target artifacts referenced by the metadata.

**21. If you only need a Kotlin/JVM server, do you need KMP?** Not necessarily; `org.jetbrains.kotlin.jvm` is simpler if there is no multi-target sharing need.

**22. Why check Gradle/Kotlin compatibility first?** Plugins/compilers/Gradle/AGP/Xcode have specific support ranges; using "latest everything" can break.

**23. Up to which Gradle version does Kotlin 2.4.21 support according to the current guide?** Documented up to Gradle **9.7.0** at the time of writing; do not assume support for Gradle 9.9.

**24. Does `:app:run` passing prove JS tests pass?** No; run `:shared:jsNodeTest`/`:shared:check` in the right scope.

## 30. Quality Checklist for a Kotlin Multiplatform Module

- [ ] Correct plugin `org.jetbrains.kotlin.multiplatform` with pinned version.
- [ ] KMP plugin/Gradle Wrapper/JDK are within the published compatibility range.
- [ ] Android KMP AGP plugin and Xcode (if used) verified for target hosts.
- [ ] Only targets that actually must be built/tested/published are declared.
- [ ] `commonMain` uses only common-compatible APIs.
- [ ] Platform-specific APIs/dependencies are placed in the right `jvmMain`, `jsMain`, `iosMain`, etc.
- [ ] KMP source-set `dependsOn` is not confused with task `dependsOn`.
- [ ] Default hierarchy template preferred; manual edges used only with clear rationale.
- [ ] Expected declarations have actual implementations for all required targets.
- [ ] Interfaces/DI preferred over `expect`/`actual` classes when sufficient.
- [ ] `commonTest` uses `kotlin("test")` for shared assertions.
- [ ] JVM/JS/native tests have corresponding test runners/hosts/toolchains.
- [ ] JS Node tests are not confused with browser tests; Node/npm downloads follow policy.
- [ ] Java consumers use Gradle project dependencies / variant-aware resolution.
- [ ] Java interop imports/API signatures are compile-tested on JVM.
- [ ] Java plugin / legacy `withJava` is not mechanically forced into KMP modules.
- [ ] KMP root metadata and target artifacts are published together when releasing a library.
- [ ] CI test matrix reflects targets actually verified without overclaiming.
- [ ] Build Cache/Configuration Cache enabled when plugins/build logic are compatible.
- [ ] Codegen tasks do not overwrite output roots across targets.
- [ ] IDE has imported/synced the Gradle model after target/source-set changes.
- [ ] Kotlin plugin version catalog is synchronized and included builds resolve properly when needed.
- [ ] Kotlin deprecations/migration guides are read before upgrading versions.
- [ ] Before release, verify artifacts include the JVM and JS/native variants required by consumers.

## 31. Official Documentation

- [Kotlin — Multiplatform Gradle DSL Reference](https://kotlinlang.org/docs/multiplatform/multiplatform-dsl-reference.html): plugin ID/version, targets, `sourceSets`, compilations, compiler options, dependencies.
- [Kotlin — KMP Compatibility Guide](https://kotlinlang.org/docs/multiplatform/multiplatform-compatibility-guide.html): Kotlin–Gradle–AGP–Xcode matrix and migration/deprecation.
- [Kotlin — Kotlin Releases](https://kotlinlang.org/docs/releases.html): Kotlin/KMP plugin 2.4.21 as of 11/2026.
- [Kotlin — Basics of KMP Project Structure](https://kotlinlang.org/docs/multiplatform/multiplatform-discover-project.html): target/source-set graph, common and platform declarations.
- [Kotlin — Source Set Hierarchy](https://kotlinlang.org/docs/multiplatform/multiplatform-hierarchy.html): default template, manual `dependsOn`, intermediate sets.
- [Kotlin — Expected and Actual Declarations](https://kotlinlang.org/docs/multiplatform/multiplatform-expect-actual.html): `expect`/`actual` implementation rules and alternatives.
- [Kotlin — Adding KMP Dependencies](https://kotlinlang.org/docs/multiplatform/multiplatform-add-dependencies.html): common/platform dependencies and variants.
- [Kotlin — Configure a Gradle Project](https://kotlinlang.org/docs/gradle-configure-project.html): JVM toolchain, `kotlin.test` JVM test variants.
- [Kotlin — JS Project Setup](https://kotlinlang.org/docs/js-project-setup.html): JS Node/browser targets and test runners/npm.
- [Kotlin — Run Kotlin/JS](https://kotlinlang.org/docs/running-kotlin-js.html): `jsNodeDevelopmentRun` for executable Node apps.
- [Kotlin — Run Tests in Kotlin/JS](https://kotlinlang.org/docs/js-running-tests.html): Mocha/Browser testing and dependencies.
- [Kotlin — Publishing KMP Libraries](https://kotlinlang.org/docs/multiplatform/multiplatform-publish-lib-setup.html): root `KotlinMultiplatform` publication and target artifacts.
- [Kotlin — AGP9 Migration](https://kotlinlang.org/docs/multiplatform/multiplatform-project-agp-9-migration.html): Android-KMP library plugin and legacy migration.
- [Kotlin — Recommended KMP Project Structure](https://kotlinlang.org/docs/multiplatform/multiplatform-project-recommended-structure.html): shared modules and app entry points.
- [Gradle — Variant-Aware Resolution](https://docs.gradle.org/current/userguide/variant_aware_resolution.html): Gradle attributes/variants and library consumption.
- [Gradle — Multi-Project Builds](https://docs.gradle.org/current/userguide/multi_project_builds.html): `include` and project dependency organization.
- [Gradle — Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html): Java 17 compiler selection, daemon vs task toolchains.
- [Gradle — Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html): version pinning and wrapper generation.