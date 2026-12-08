# Precompiled Script Plugins with Groovy DSL or Kotlin DSL in Gradle

## 1. Why use a precompiled script plugin?

In a multi-module Gradle project, `build.gradle.kts` or `build.gradle` files often repeat the same rules: Java version, how JUnit runs, repositories, code style checks, publishing conventions, or task registrations. If you copy each block into every module, a policy change (such as moving to Java 17) must be updated in many places, easily causing configuration drift.

A **precompiled script plugin** lets you move those Gradle DSL blocks into **a separate script file that Gradle compiles into a real plugin**. Each module then applies the plugin explicitly via `plugins { id("...") }`.

General mechanism:

~~~text
build-logic (or buildSrc)
    └── src/main/kotlin/company.java-conventions.gradle.kts
        or src/main/groovy/java-conventions.gradle
                    |
                    v
           Gradle compiles script
                    |
                    v
             plugin ID generated
                    |
                    v
core/build.gradle.kts -> plugins { id("company.java-conventions") }
app/build.gradle.kts  -> plugins { id("company.java-conventions") }
                    |
                    v
     same Java/toolchain/test policy per project
~~~

This is **a way to share build logic**, not a dependency for the Java application's classpath. Java code in `src/main/java` remains separate from Gradle plugin code in `build-logic/src/main/kotlin` or `src/main/groovy`.

After this lesson, you will be able to:

- Distinguish **script plugins applied from a file**, **precompiled script plugins**, and **binary plugins**.
- Set up an included build `build-logic` or `buildSrc` to provide convention plugins.
- Write precompiled script plugins in **Kotlin DSL (`.gradle.kts`)** or **Groovy DSL (`.gradle`)**, assign the right plugin ID, and apply them to subprojects.
- Understand `kotlin-dsl` vs `groovy-gradle-plugin`, source directories, and package rules.
- Know when to use `pluginManagement { includeBuild("build-logic") }`.
- Declare external plugins **on `build-logic`'s classpath**, avoiding unsupported `version`/`apply false` errors inside the precompiled script plugin itself.
- Use the `plugins` block so Gradle generates type-safe accessors in time.
- Build a **multi-module Java 17** example sharing one convention plugin, with `javac`/`java` and stdout verification.
- Avoid cross-project `subprojects { }` configuration, isolate version catalogs across builds, and diagnose unresolved plugin/extension errors.
- Follow rules to keep plugins testable, safe for lazy configuration, Configuration Cache, and CI.

The primary examples use the Gradle Wrapper and Kotlin DSL. The Groovy section is presented as an **independent alternative**; do not mix both ways of creating the same plugin ID into one build.

## 2. Three approaches to writing build logic

| Approach | Format | When to use? | Drawbacks |
| --- | --- | --- | --- |
| **Traditional script plugin** | `common.gradle`/`common.gradle.kts`, applied from a file. | A small experiment or legacy build. | Logic scatters easily, lacks full type-safe accessors, poorly suited for large organizations. |
| **Precompiled script plugin** | `src/main/kotlin/*.gradle.kts` or `src/main/groovy/*.gradle`. | Sharing build rules across modules, convention plugins. | Needs a plugin-producing build, compiles plugin code, requires understanding separate classpaths. |
| **Binary plugin** | Java/Kotlin/Groovy class implementing `Plugin<Project>`, compiled into a plugin JAR. | Complex logic, rich APIs, distribution across multiple builds/orgs. | Must write implementation classes, configure publishing, and test like real software. |

### Traditional script plugin

~~~kotlin
// app/build.gradle.kts
apply(from = "../gradle/java-settings.gradle.kts")
~~~

Calling `apply(from = ...)` evaluates a script file against the current build; it does **not** produce a plugin with a stable ID like `company.java-conventions`. When build logic grows, scattered applied scripts make it hard to trace configuration sources and lack type-safe API support.

### Precompiled script plugin

~~~kotlin
// app/build.gradle.kts
plugins {
    id("company.java-conventions")
}
~~~

The plugin has been compiled by `build-logic` or `buildSrc` and registered by ID. Gradle can resolve/apply it early via the Plugin DSL; the logic has a clear name and modules explicitly state which conventions they apply.

### Binary plugin

~~~kotlin
// Illustrates the plugin class shape, not a complete Java/Kotlin file.
class ExamplePlugin : Plugin<Project> {
    override fun apply(target: Project) {
        target.plugins.apply("java")
    }
}
~~~

The Kotlin snippet above uses Gradle APIs, must be placed in a proper plugin project, and requires an ID declaration for Gradle to apply it. For relatively concise rules like Java toolchain and test dependencies, a **precompiled script plugin is usually easier to read**.

## 3. Two places to store plugins: `buildSrc` and included `build-logic`

### `buildSrc`

Gradle recognizes the special `buildSrc` directory in the root project; it compiles the build logic inside before configuring project build scripts. Classes/plugins from `buildSrc` sit on the build-script classpath of the root build.

~~~text
workspace/
├── settings.gradle.kts
├── build.gradle.kts
├── app/build.gradle.kts
└── buildSrc/
    ├── build.gradle.kts
    └── src/main/kotlin/java-conventions.gradle.kts
~~~

**Pros:** quick setup, no need for `includeBuild("buildSrc")` in Settings. **Cons:** changing `buildSrc` can invalidate configuration across many projects; harder to separate scopes/development cycles in large repositories. `buildSrc` is a separate build, not just an ordinary Java source folder of the app.

### Included `build-logic`

~~~text
workspace/
├── settings.gradle.kts
├── app/build.gradle.kts
└── build-logic/
    ├── settings.gradle.kts
    ├── build.gradle.kts
    └── src/main/kotlin/company.java-conventions.gradle.kts
~~~

In root Settings:

~~~kotlin
pluginManagement {
    includeBuild("build-logic")
}

rootProject.name = "workspace"
include("app")
~~~

This is a **composite build used to provide plugins**. `build-logic` has its own Settings, repositories, dependencies, and sources. The plugin ID generated by `build-logic`'s source file is applied by consumers via the Plugin DSL.

Pros: build logic has clear boundaries, is easy to develop/test independently, and organizes multiple convention plugins cleanly. Do not confuse `includeBuild("build-logic")` with `include("build-logic")`: the former adds **another build**, whereas the latter creates an ordinary **subproject**.

### Which option to choose?

- Small build, very few conventions: `buildSrc` may be enough.
- Large multi-project or needing isolated plugin logic: included `build-logic` usually makes more sense.
- Plugin needs publishing to repositories that do not share a source tree: a **plugin project/published binary plugin** may fit.
- If root only needs a few simple conventions, avoid building an unnecessarily complex plugin system.

**The primary lab chooses included `build-logic`**, so you can clearly see where every file lives. `buildSrc` is shown as an alternative in section 8.

## 4. Kotlin DSL: plugin-producing builds use `kotlin-dsl`

Plugins authored with **Kotlin DSL** are normally placed under `src/main/kotlin` in `build-logic`:

~~~text
build-logic/
├── settings.gradle.kts
├── build.gradle.kts
└── src/main/kotlin/
    └── com/acme/java-conventions.gradle.kts
~~~

`build-logic/build.gradle.kts`:

~~~kotlin
plugins {
    `kotlin-dsl`
}

repositories {
    gradlePluginPortal()
    mavenCentral()
}
~~~

**Syntax note:** `` `kotlin-dsl` `` here is written as a backticked Kotlin identifier, equivalent in practice to:

~~~kotlin
plugins {
    id("org.gradle.kotlin.kotlin-dsl")
}
~~~

The idiomatic form in Gradle remains ``plugins { `kotlin-dsl` }``; the remaining examples use that form. Do not add an arbitrary version to the Kotlin DSL plugin without checking compatibility with the active Gradle runtime.

`kotlin-dsl` handles:
- Configuring the compilation environment for Kotlin DSL scripts.
- Compiling `.gradle.kts` files in the plugin source set.
- Generating plugin adapters/registrations so plugins can be applied by ID.
- Providing Gradle APIs and appropriate type-safe Kotlin DSL tooling.
- Supporting IDE completion and compile-time checks for shared logic.

**Classpath difference:** `repositories` in `build-logic/build.gradle.kts` resolves **`build-logic`'s own dependencies**, not automatically configuring `mavenCentral()` for Java subprojects. If the convention wants Java modules to use Maven Central, place `repositories { mavenCentral() }` **inside the precompiled plugin itself**, as in the lab in section 5.

## 5. Complete Kotlin DSL lab: Java 17, two modules, one convention plugin

Goals:
- Root build has `:core` and `:app`.
- Included `build-logic` provides plugin ID `com.acme.java-conventions`.
- The convention plugin applies the Java plugin, sets toolchain 17, repositories/JUnit dependencies, and configures Test tasks.
- `:core` contains a reusable Java class; `:app` is the application running a main class.
- Both modules **do not** copy-paste long Java toolchain/JUnit blocks, instead calling only `id("com.acme.java-conventions")`.
- `:app:run` produces exact stdout verifying Java source/classpath, while `:core:test` and `:app:test` verify the JUnit setup.

### 5.1. Complete directory tree

~~~text
precompiled-conventions-lab/
├── settings.gradle.kts
├── build.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
├── build-logic/
│   ├── settings.gradle.kts
│   ├── build.gradle.kts
│   └── src/main/kotlin/com/acme/
│       └── java-conventions.gradle.kts
├── core/
│   ├── build.gradle.kts
│   ├── src/main/java/demo/core/Greeting.java
│   └── src/test/java/demo/core/GreetingTest.java
└── app/
    ├── build.gradle.kts
    ├── src/main/java/demo/app/Main.java
    └── src/test/java/demo/app/MainTest.java
~~~

Assume the Gradle Wrapper has been created and points to a Gradle release compatible with JDK 17 and the Kotlin DSL plugin. The first test run may require network access to download JUnit from Maven Central. If the machine lacks JDK 17, install a JDK or configure a Java toolchain resolver; declaring `JavaLanguageVersion.of(17)` does not guarantee Gradle has a place to download a JDK.

### 5.2. Root `settings.gradle.kts`

~~~kotlin
pluginManagement {
    includeBuild("build-logic")
    repositories {
        gradlePluginPortal()
    }
}

rootProject.name = "precompiled-conventions-lab"
include("core", "app")
~~~

**Meaning:**

1. `pluginManagement.includeBuild("build-logic")` brings the plugin-producing build into **plugin resolution**, processed early.
2. `gradlePluginPortal()` is the repository to resolve other plugins if needed; it does **not** replace Maven Central for Java dependencies.
3. `include("core", "app")` creates subprojects `:core` and `:app`.
4. `build-logic` is **not** a `:build-logic` subproject via `include`; it has its own build identity.
5. Do not also declare `include("build-logic")` alongside it just to make plugins available.

### 5.3. Root `build.gradle.kts`

~~~kotlin
plugins {
    base
}
~~~

Root gets Base lifecycle tasks like `build`/`check`, yet **does not automatically apply conventions to every module**. Each module declares plugins in its own `plugins` block. This avoids opaque cross-project configuration like `subprojects { plugins.apply(...) }`.

### 5.4. `build-logic/settings.gradle.kts`

~~~kotlin
rootProject.name = "build-logic"
~~~

This is the independent Settings file of the included build. If you need separate plugin resolution or separate version catalogs for `build-logic`, configure them **in this Settings**, rather than assuming the root Settings are reused.

### 5.5. `build-logic/build.gradle.kts`

~~~kotlin
plugins {
    `kotlin-dsl`
}

repositories {
    gradlePluginPortal()
    mavenCentral()
}
~~~

In this lab, the precompiled script only uses the core Gradle Java plugin; thus **no external plugin implementation dependency is needed** in `build-logic.dependencies`. Section 11 covers the external plugin case.

### 5.6. `build-logic/src/main/kotlin/com/acme/java-conventions.gradle.kts`

~~~kotlin
package com.acme

plugins {
    java
}

// Applied to each Project when that Project requests this plugin.
repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    testImplementation(platform("org.junit:junit-bom:5.11.4"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
~~~

This is a **complete precompiled script plugin file**:

- `package com.acme` is the Kotlin DSL script's package declaration.
- Filename `java-conventions.gradle.kts` contributes the trailing `java-conventions` part of the plugin ID.
- Package + filename produces plugin ID **`com.acme.java-conventions`**.
- `plugins { java }` applies the core Java plugin to each consumer project; because it is applied early, the script gets the `java { ... }` type-safe accessor.
- `repositories { mavenCentral() }` configures repositories of **the consumer Project**, not `build-logic`'s plugin dependency repository.
- `testImplementation(...)` and `testRuntimeOnly(...)` add JUnit to the consumer project's test configurations.
- `tasks.withType<Test>().configureEach` configures Test tasks lazily, including tasks registered later, rather than eagerly looking up by name.
- `useJUnitPlatform()` ensures JUnit Jupiter tests are run properly by Gradle Test tasks.
- `JavaLanguageVersion.of(17)` selects a Java 17 toolchain for Java plugin tasks per Gradle conventions.

**Origin of the plugin ID:** the ID is not inferred from Java package `demo.core` or root project name; the ID comes from the **plugin script file's package** and its filename minus `.gradle.kts`.

### 5.7. `core/build.gradle.kts`

~~~kotlin
plugins {
    id("com.acme.java-conventions")
    `java-library`
}
~~~

`java-library` adds library-module conventions and dependency configurations such as `api`/`implementation`. It applies the Java plugin, just as the convention plugin also applies Java; applying the same core Java plugin multiple times is handled idempotently by Gradle.

If you only need Java classes without a library API, `id("com.acme.java-conventions")` is enough to get Java tasks. In this lesson, `java-library` makes intent clear: `:core` provides a library to `app`.

Do not repeat `java { toolchain { ... } }` here if the project agrees to use the team's default. To override per module needs, see section 12.

### 5.8. `core/src/main/java/demo/core/Greeting.java`

~~~java
package demo.core;

public final class Greeting {
    private Greeting() {
    }

    public static String text() {
        return "Hello from core";
    }
}
~~~

### 5.9. `core/src/test/java/demo/core/GreetingTest.java`

~~~java
package demo.core;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class GreetingTest {
    @Test
    void returnsExpectedText() {
        assertEquals("Hello from core", Greeting.text());
    }
}
~~~

Because the convention plugin already configured JUnit dependencies and `useJUnitPlatform()`, `core` does not need to repeat the test dependencies block.

### 5.10. `app/build.gradle.kts`

~~~kotlin
plugins {
    id("com.acme.java-conventions")
    application
}

dependencies {
    implementation(project(":core"))
}

application {
    mainClass.set("demo.app.Main")
}
~~~

`application` is the core Application plugin, creating `run` and application distributions. Because the convention plugin already applied `java`, `application` can still apply its additional capabilities.

`implementation(project(":core"))` is a **Java project dependency** from `:app` to `:core`. It puts `demo.core.Greeting` on the compiler/runtime classpath, rather than merely a task execution relation `dependsOn(":core:build")`.

### 5.11. `app/src/main/java/demo/app/Main.java`

~~~java
package demo.app;

import demo.core.Greeting;

public final class Main {
    private Main() {
    }

    public static String line() {
        return "PRECOMPILED_OK=" + Greeting.text();
    }

    public static void main(String[] args) {
        System.out.println(line());
        System.out.println("ARG_COUNT=" + args.length);
    }
}
~~~

### 5.12. `app/src/test/java/demo/app/MainTest.java`

~~~java
package demo.app;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class MainTest {
    @Test
    void usesCoreLibrary() {
        assertEquals("PRECOMPILED_OK=Hello from core", Main.line());
    }
}
~~~

### 5.13. Run commands and output

From the root of `precompiled-conventions-lab`:

~~~bash
./gradlew --version
./gradlew projects

# Verify the ID resolves and Java compile tasks exist.
./gradlew :core:tasks --all
./gradlew :app:tasks --all

# Build Java library and app.
./gradlew :core:build
./gradlew :app:build

# Test both modules via selector from root.
./gradlew test

# Run the program.
./gradlew -q :app:run --args="alpha beta"

# Test the separate plugin build once.
./gradlew :build-logic:build
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat --version
.\gradlew.bat projects
.\gradlew.bat :core:build
.\gradlew.bat :app:build
.\gradlew.bat test
.\gradlew.bat -q :app:run --args="alpha beta"
~~~

**Exact two lines printed to stdout by `Main.main`:**

~~~text
PRECOMPILED_OK=Hello from core
ARG_COUNT=2
~~~

The `run` task may print extra Gradle/daemon messages, especially without `-q` or if the environment emits warnings. The two lines above are the **Java code's stdout**, not a guaranteed full Gradle transcript.

Both `:core:test` and `:app:test` should pass once classpaths and JDK/JUnit are configured properly. Individual test logs do not need to be printed to treat assertions as passing; inspect each module's `build/reports/tests/test/index.html` or Gradle task outcomes. Looking under `core/build/reports/tests/test` and `app/build/reports/tests/test` assumes the project `buildDirectory` is still at its default.

**Note:** `./gradlew test` from the root selects test tasks across the subproject hierarchy; it **does not automatically run tests of included `build-logic`** just because its plugin is consumed. To test build logic separately, invoke `:build-logic:build` or the specific test task via its build-tree path when one exists.

### 5.14. Testing `javac`/`java` independently of Gradle

At the root, Linux/macOS:

~~~bash
mkdir -p build/manual/core build/manual/app

javac -encoding UTF-8 -d build/manual/core \
    core/src/main/java/demo/core/Greeting.java

javac -encoding UTF-8 -cp build/manual/core \
    -d build/manual/app \
    app/src/main/java/demo/app/Main.java

java -cp build/manual/core:build/manual/app \
    demo.app.Main alpha beta
~~~

PowerShell:

~~~powershell
New-Item -ItemType Directory -Force build/manual/core | Out-Null
New-Item -ItemType Directory -Force build/manual/app | Out-Null
javac -encoding UTF-8 -d build/manual/core core/src/main/java/demo/core/Greeting.java
javac -encoding UTF-8 -cp build/manual/core -d build/manual/app app/src/main/java/demo/app/Main.java
java -cp "build/manual/core;build/manual/app" demo.app.Main alpha beta
~~~

Result remains:

~~~text
PRECOMPILED_OK=Hello from core
ARG_COUNT=2
~~~

This checks **Java source and Java classpath**, without proving Gradle resolved the precompiled script plugin or ran tests. Use the Wrapper and `:app:tasks`/`:core:test`/`:app:run` to verify real build logic.

On Linux/macOS, the Java classpath separator is `:`; on Windows it is `;`. That colon **is not the same as** the `:` in a Gradle task path.

## 6. Groovy DSL: creating the equivalent plugin with `groovy-gradle-plugin`

The same idea can be written in **Groovy DSL**. Gradle supports precompiled `.gradle` scripts via the **`groovy-gradle-plugin`** plugin in `build-logic`. It differs from the core Gradle `groovy` plugin, which compiles **application Groovy code**.

To avoid plugin name/classpath collisions, treat this as a **separate alternative project layout**, rather than creating two plugins with the same ID side by side in the same source set.

### 6.1. Groovy structure

~~~text
precompiled-groovy-lab/
├── settings.gradle
├── build-logic-groovy/
│   ├── settings.gradle
│   ├── build.gradle
│   └── src/main/groovy/java-common-conventions.gradle
├── core/
│   ├── build.gradle
│   └── src/main/java/demo/core/Greeting.java
└── app/
    ├── build.gradle
    └── src/main/java/demo/app/Main.java
~~~

You can reuse **the Java classes and JUnit test classes from the section 5 lab**, placed under `src/main/java` and `src/test/java`. Java sources do not change just because Gradle build scripts switch from Kotlin DSL to Groovy DSL.

### 6.2. Root `settings.gradle`

~~~groovy
pluginManagement {
    includeBuild('build-logic-groovy')
    repositories {
        gradlePluginPortal()
    }
}

rootProject.name = 'precompiled-groovy-lab'
include 'core', 'app'
~~~

### 6.3. `build-logic-groovy/settings.gradle`

~~~groovy
rootProject.name = 'build-logic-groovy'
~~~

### 6.4. `build-logic-groovy/build.gradle`

~~~groovy
plugins {
    id 'groovy-gradle-plugin'
}

repositories {
    gradlePluginPortal()
    mavenCentral()
}
~~~

`groovy-gradle-plugin` configures the plugin scripts source set at `src/main/groovy`, generates adapters/plugin metadata, and compiles Groovy scripts so consumers can apply the ID derived from the filename.

### 6.5. `build-logic-groovy/src/main/groovy/java-common-conventions.gradle`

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
    testImplementation platform('org.junit:junit-bom:5.11.4')
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

tasks.withType(Test).configureEach {
    useJUnitPlatform()
}
~~~

Filename `java-common-conventions.gradle` creates plugin ID **`java-common-conventions`**. This Groovy example uses no `package`. Per Gradle's precompiled script guide, Groovy DSL precompiled script plugins **do not support package declarations the way Kotlin DSL does**; keeping files in `src/main/groovy` with filename-based IDs is the clearest approach.

**Comparison with Kotlin DSL:**

| Kotlin DSL | Groovy DSL |
| --- | --- |
| `src/main/kotlin/*.gradle.kts` | `src/main/groovy/*.gradle` |
| ``plugins { `kotlin-dsl` }`` in plugin build | `plugins { id 'groovy-gradle-plugin' }` |
| `id("java")` or `java` | `id 'java'` |
| `JavaLanguageVersion.of(17)` + `.set(...)` | Assign `languageVersion = JavaLanguageVersion.of(17)` |
| `tasks.withType<Test>().configureEach { }` | `tasks.withType(Test).configureEach { }` |
| Can declare Kotlin `package` for ID prefix | Avoid `package` in Groovy precompiled scripts, use filename ID |
| Static typing, clear accessors | Dynamic DSL is concise, though many errors surface during configuration/runtime |

### 6.6. Consumer `core/build.gradle`

~~~groovy
plugins {
    id 'java-common-conventions'
    id 'java-library'
}
~~~

### 6.7. Consumer `app/build.gradle`

~~~groovy
plugins {
    id 'java-common-conventions'
    id 'application'
}

dependencies {
    implementation project(':core')
}

application {
    mainClass = 'demo.app.Main'
}
~~~

Because the Java sources remain `Greeting` and `Main` from the Kotlin lab, running:

~~~bash
./gradlew -q :app:run --args="alpha beta"
~~~

still prints:

~~~text
PRECOMPILED_OK=Hello from core
ARG_COUNT=2
~~~

In the Groovy variant, root `build.gradle` can be empty or apply `base` if root lifecycle tasks are desired; never confuse the **consumer** `build.gradle` with `build-logic-groovy`'s `build.gradle`.

### 6.8. Can a Kotlin DSL consumer apply a Groovy-authored plugin?

Yes. The Gradle Plugin DSL resolves plugins by **ID**, without requiring the consumer script's language to match the plugin source's language. For example, in a Kotlin app:

~~~kotlin
plugins {
    id("java-common-conventions")
    application
}
~~~

can still apply a plugin compiled from Groovy `.gradle`, provided the plugin build is included/resolved properly. Likewise, a Groovy consumer build script can apply a precompiled plugin written in Kotlin DSL.

**Do not confuse the plugin source language with the application's Java/Groovy/Kotlin source.** A project written entirely in Java 17 can have either Kotlin DSL or Groovy DSL build logic.

## 7. Comparing Kotlin DSL and Groovy DSL for writing precompiled plugins

| Criterion | Kotlin DSL | Groovy DSL |
| --- | --- | --- |
| Script extension | `.gradle.kts` | `.gradle` |
| Plugin build plugin | `kotlin-dsl` | `groovy-gradle-plugin` |
| Default directory | `src/main/kotlin` | `src/main/groovy` |
| Type-safe accessors | Strong, generated from plugins applied early. | Dynamic Groovy DSL with its own DSL conveniences. |
| Compiler diagnostics | Many mistakes caught when compiling Kotlin DSL plugins. | Many dynamic accesses fail only during configuration/runtime. |
| Plugin ID | Filename + Kotlin package if declared. | Primarily filename in Groovy precompiled examples. |
| Applying external plugins | ID in precompiled `plugins`, implementation on `build-logic` classpath. | Same principle. |
| Consumer DSL | Can be Groovy or Kotlin. | Can be Groovy or Kotlin. |
| Modern recommendation | Usually preferred for strong code completion/refactoring. | Valuable for existing Groovy codebases and Groovy-fluent teams. |
| Test/CI | Run TestKit or `build-logic` tests as a plugin project. | Same. |

There is no reason to rewrite Java source files when migrating build scripts from Groovy to Kotlin. However, when **converting precompiled plugin source**, you must convert the **host plugin build** (`groovy-gradle-plugin` ↔ `kotlin-dsl`), DSL property assignments, plugin ID/package, dependencies, and test expectations.

## 8. `buildSrc` alternative instead of `build-logic`

To minimize Settings declarations in a small project, you can use `buildSrc`:

~~~text
small-project/
├── settings.gradle.kts
├── app/build.gradle.kts
└── buildSrc/
    ├── build.gradle.kts
    └── src/main/kotlin/java-conventions.gradle.kts
~~~

`buildSrc/build.gradle.kts`:

~~~kotlin
plugins {
    `kotlin-dsl`
}

repositories {
    gradlePluginPortal()
}
~~~

`buildSrc/src/main/kotlin/java-conventions.gradle.kts`:

~~~kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}
~~~

`app/build.gradle.kts`:

~~~kotlin
plugins {
    id("java-conventions")
}
~~~

**No need** for `includeBuild("buildSrc")` in main `settings.gradle.kts`: Gradle automatically detects `buildSrc` at the root. This is an **alternative layout** — do not copy `build-logic` from the main lab into `buildSrc` and apply two plugins doing the same thing indiscriminately.

Pros: simpler setup. Cost: every build script in the root build can be affected when `buildSrc` logic changes, causing invalidation, and testing/organizing dependencies can become harder in large codebases. Therefore, in large multi-project builds, included `build-logic` is commonly used to isolate convention plugins.

### Is `buildSrc` a `:buildSrc` subproject?

Not in the `include("buildSrc")` sense. It is an automatic build logic mechanism managed by Gradle as a separate build. When you need to run `buildSrc` tests, check task addressing for your Gradle version; do not assume you should add it as an included subproject.

## 9. How plugin IDs are derived from filename, package, and scope

### 9.1. Project plugin

File:

~~~text
build-logic/src/main/kotlin/code-quality.gradle.kts
~~~

has ID:

~~~text
code-quality
~~~

File:

~~~text
build-logic/src/main/kotlin/com/acme/java-conventions.gradle.kts
~~~

with the line:

~~~kotlin
package com.acme
~~~

has ID:

~~~text
com.acme.java-conventions
~~~

Directory paths make code easy to navigate by convention, but the ID prefix comes from a **valid package declaration** plus the plugin filename. Merely creating the `com/acme` folder without `package com.acme` **is not a reliable way to create a plugin ID prefix**.

Plugin ID rules:
- Do not use the reserved `org.gradle` prefix for internal plugins.
- Do not collide with core Gradle plugin IDs.
- Keep filename/package consistent with consumer `plugins { id("...") }`.
- Independent of Java class names in the app.

### 9.2. Settings plugins and init plugins: different file suffixes

| Source script | Plugin target | Where is it used? |
| --- | --- | --- |
| `quality.gradle.kts` or `quality.gradle` | `Plugin<Project>` | Project `build.gradle(.kts)`. |
| `quality.settings.gradle.kts` or `quality.settings.gradle` | `Plugin<Settings>` | `settings.gradle(.kts)`. |
| `quality.init.gradle.kts` or `quality.init.gradle` | `Plugin<Gradle>` | Init-script/global Gradle scope. |

For example, a precompiled script file named `quality.settings.gradle.kts` has plugin ID **`quality`** (the `.settings.gradle.kts` suffix indicates the target, and does not become a `.settings` segment in the plugin ID by default). When a consumer applies it from Settings:

~~~kotlin
pluginManagement {
    includeBuild("settings-logic")
}

plugins {
    id("quality")
}

rootProject.name = "sample"
~~~

This is an **illustrative Settings snippet**: it only works if `settings-logic` actually builds a Settings-target plugin with ID `quality`. Do not take a Project-target plugin `quality.gradle.kts` and apply it in Settings, because the plugin target is wrong.

Plugin ID and plugin target are **two separate concepts**: the filename determines both the ID and the `Project`/`Settings`/`Gradle` scope, so suffixes like `.settings.gradle.kts` must be read with their proper meaning.

### 9.3. No `version` or `apply false` directly inside precompiled `plugins`

In an ordinary project `build.gradle.kts`, you may see:

~~~kotlin
plugins {
    id("some.external.plugin") version "1.2.3" apply false
}
~~~

However, **the snippet above is syntax for the ordinary project Plugin DSL, invalid inside a precompiled script plugin file**. Per Gradle's guide, a precompiled script plugin's `plugins { }` block **does not support** `version "..."` or `apply false`.

Instead of specifying a version inside the precompiled file, place the plugin implementation in the **plugin-producing build's dependencies**, and have the precompiled file apply the ID without a version. The next section explains this clearly.

## 10. External plugins in precompiled script plugins: two configuration layers

Suppose a team has a convention plugin that needs to apply an external Gradle plugin. You must separate:

1. **Plugin implementation classpath**: `build-logic` dependencies, so the script compiler and runtime can find the plugin classes.
2. **Plugin application**: `plugins { id("external.plugin.id") }` inside the precompiled script, so each consumer Project actually applies that plugin.

### 10.1. External Gradle plugin example from Gradle docs

`build-logic/build.gradle.kts`:

~~~kotlin
plugins {
    `kotlin-dsl`
}

repositories {
    gradlePluginPortal()
    mavenCentral()
}

dependencies {
    implementation("com.bmuschko:gradle-docker-plugin:6.4.0")
}
~~~

Precompiled script file `build-logic/src/main/kotlin/docker-conventions.gradle.kts`:

~~~kotlin
plugins {
    id("com.bmuschko.docker-remote-api")
}
~~~

**This is an example of classpath and plugin ID declaration from Gradle documentation, not a runnable Docker lab.** Version `6.4.0` is an illustrative doc reference; to run on newer Gradle/JDK versions, check real version compatibility. The plugin may also require a Docker daemon, credentials, and additional setup.

Here:
- The implementation version is declared **once** in `build-logic.dependencies.implementation`.
- The precompiled script's `plugins` block only writes the ID, **without** `version "6.4.0"`.
- `apply false` is not supported in precompiled scripts.
- If you want plugin classes on the classpath **without applying them yet**, only add the dependency in `build-logic` and **omit the ID from the precompiled `plugins` block**.
- `repositories { ... }` in the plugin-producing build only resolves the plugin's artifact classes; consumer repositories for Java dependencies remain separate.

### 10.2. Plugin marker artifacts and implementation modules

An external plugin normally has a **plugin marker** of the form:

~~~text
plugin.id:plugin.id.gradle.plugin:version
~~~

The marker maps the plugin ID to the implementation module. In `build-logic.dependencies`, you can use the implementation module coordinates directly or the marker coordinates if supported by Gradle/the plugin repository. Do not write:

~~~kotlin
// Anti-example of intent: this is a Java app dependency and does not provide
// the plugin implementation to a precompiled script plugin build.
dependencies {
    implementation("com.bmuschko:gradle-docker-plugin:6.4.0")
}
~~~

inside **app** and expect `docker-conventions` to compile. The dependency must be declared **inside the `build-logic` build**. The code fragments look identical, yet placement **determines the classpath**.

### 10.3. Type-safe accessors only appear when plugins are applied early

If a precompiled script has:

~~~kotlin
plugins {
    `java-library`
}
~~~

then `java { toolchain { ... } }` and Java plugin accessors can be generated for script compilation. If you remove `java-library` from `plugins` and instead write:

~~~kotlin
apply(plugin = "java-library")

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}
~~~

inside the same precompiled script, the Kotlin DSL compiler **may not have** the type-safe `java` accessor when compiling the body because the Plugin DSL did not apply it early. When forced to apply late, use the typed extensions API (`extensions.configure<JavaPluginExtension> { ... }`) with proper imports/classpath — or better yet, apply the plugin in the `plugins` block.

Likewise, `apply false` at root does not create tasks/extensions on consumers; any Project that needs a plugin must **actually apply it**.

### 10.4. Version catalogs and plugin aliases in `build-logic`

A root build's `gradle/libs.versions.toml` **does not automatically appear** under `libs` inside included `build-logic`. An included build has its own Settings and version catalogs. To share catalogs, import/declare the catalog for `build-logic` using the appropriate Settings API.

Furthermore, you **cannot always copy** a line like `alias(libs.plugins.somePlugin)` from a regular project into a precompiled script's `plugins` block. Version catalog plugin aliases are not supported there the same way as in project scripts; external plugins need the implementation classpath in the plugin-producing build and `id("...")` in the precompiled file.

Inside a precompiled script, to read library versions you can use `VersionCatalogsExtension` or explicit dependency notation, depending on Gradle version and organization policy. **Do not confuse** `libs.plugins` (plugin requests) with `libs.someLibrary` (module dependencies).

## 11. Splitting Gradle configuration into conventions rather than applying plugins indiscriminately

A precompiled script plugin is called a **convention plugin** when it bundles shared choices such as JDK version, test framework, compiler flags, code style, and publishing conventions.

### 11.1. Use defaults that are easy to override

A plugin can provide defaults using `convention(...)` instead of hard-setting `set(...)` for every consumer. For example, when you have a custom extension:

~~~kotlin
interface TeamChecksExtension {
    val enabled: Property<Boolean>
}

val checks = extensions.create<TeamChecksExtension>("teamChecks")

checks.enabled.convention(true)
~~~

This is an **illustrative Kotlin DSL snippet**, not a standalone build script; the interface can live in a `build-logic` source type and requires Gradle API imports. `convention(true)` sets the default; consumers can write `teamChecks { enabled.set(false) }` if the extension exists and accessors are generated by Gradle at the right time.

Conversely, `set(true)` is an explicit assignment that can make overriding defaults after the convention plugin is applied harder, depending on configuration order. For mandatory policy values (such as a JDK security floor), `set` may be appropriate; for per-module options, `convention` is the better choice.

### 11.2. Pick the right plugin scope

Not every module needs:
- The Java Library plugin (an application might need the Application plugin).
- The Maven Publish plugin (only published libraries need it).
- A Docker plugin (only containerized services need it).
- Full integration test infrastructure (a unit-only library may not need it).

Instead of one `company.all-conventions` plugin applying everything, split into:
- `company.java-conventions`: Java toolchain, Java test defaults.
- `company.library-conventions`: Java Library and publication conventions.
- `company.application-conventions`: Application/distributions.
- `company.quality-conventions`: Checkstyle/SpotBugs/formatting when dependencies exist.
- `company.integration-test-conventions`: adds a separate test suite.

**These IDs are design suggestions**; they do not exist automatically unless you write the corresponding files and compile the plugin. Do not apply an imaginary plugin ID expecting Gradle to invent it.

### 11.3. Why doesn't `subprojects { ... }` fully replace this?

Root can do:

~~~kotlin
subprojects {
    plugins.apply("java")
}
~~~

However, cross-project configuration hides where a module's configuration comes from, increases coupling, slows down configuration, and hinders optimizations such as Configuration Cache and isolated projects. A convention plugin applied **inside the project build script itself** clarifies responsibility and can be tested independently.

Do not view every `subprojects` block as "always wrong"; it remains a Gradle API, yet teams should prefer explicit plugin application and lazy configuration for scalable build logic.

## 12. Laziness, typed tasks, and Configuration Cache

### 12.1. Do not eagerly configure hundreds of tasks

Use:

~~~kotlin
tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
~~~

Instead of an eager pattern like:

~~~kotlin
tasks.withType<Test>().all {
    useJUnitPlatform()
}
~~~

`configureEach` configures only when a task is actually realized, aligning with Gradle task configuration avoidance. For custom tasks:

~~~kotlin
tasks.register("printBuildPolicy") {
    group = "help"
    doLast {
        println("BUILD_POLICY=java17")
    }
}
~~~

This is a **supplementary precompiled plugin snippet**; when the plugin is applied to `:core`, the task path will be `:core:printBuildPolicy`. When applied to `:app`, the path will be `:app:printBuildPolicy`. The same plugin creates **separate tasks in each Project**, not a single global task.

### 12.2. Do not abuse task actions to access `project`

A custom task configured with `doLast` that accesses `project.configurations`/`project.properties` at execution time can break Configuration Cache. When logic gets complex, create a **custom task class** with typed `@Input`/`@OutputFile` properties, wire providers at configuration time, and read only inputs inside `@TaskAction`.

Precompiled script plugins are great for **registering/configuring** tasks, whereas long action logic, complex I/O, or code needing thorough unit tests should be extracted into a task type in `build-logic`'s Kotlin/Java/Groovy sources, with the precompiled script merely wiring the tasks.

### 12.3. Plugins alter Project configuration, not the runtime app automatically

When Java source prints `PRECOMPILED_OK=...`, that is JVM application output. Changes in a Gradle plugin only affect the build model: compiler choice, test runtime, plugin-generated tasks, artifact configs. A plugin class present only on the `build-logic` classpath **does not** automatically become a library dependency for the Java application.

## 13. Testing plugins and diagnosing each layer properly

### 13.1. Verify the plugin ID resolves

~~~bash
./gradlew :core:help
./gradlew :app:help
./gradlew :core:tasks --all
./gradlew :app:tasks --all
~~~

If Gradle reports `Plugin [id: 'com.acme.java-conventions'] was not found`, the cause usually lies in Settings `pluginManagement.includeBuild`, the `build-logic` path, filename/package/ID, or `build-logic` compilation. **Do not** try to fix it by adding `implementation("com.acme:...")` to the Java app dependencies; those are two separate classpaths.

### 13.2. `build-logic` is a separate build

~~~bash
./gradlew :build-logic:build
~~~

The build-tree task path above works when the included build identity is `build-logic` and there is no namespace collision. It isolates compilation errors in the convention plugin from Java source errors in the app. You can also run inside the `build-logic` directory directly if a compatible Gradle/Wrapper is present, remembering it has its own Settings and repositories.

### 13.3. Inspect the task graph

~~~bash
./gradlew :app:build --dry-run
./gradlew :core:test --dry-run
./gradlew :app:run --info
~~~

`--dry-run` only prints the planned graph and **does not** run the Java compiler or tests; `--info` prints extra diagnostic logs. When a task is `UP-TO-DATE` or `FROM-CACHE`, the absence of new compiler action logs does not mean Gradle skipped the plugin.

### 13.4. Inspect the Java toolchain

~~~bash
./gradlew --version
./gradlew -q javaToolchains
./gradlew :core:compileJava --info --rerun-tasks
./gradlew :app:test --info --rerun-tasks
~~~

`javaToolchains` reports **available JDK installations**, not automatically which installation a specific task uses. Inspect `JavaCompile.javaCompiler`/`Test.javaLauncher` and `--info` logs when needed. `./gradlew --version` reflects Gradle's runtime JVM, which can differ from the Java 17 compiler/test toolchain.

### 13.5. Test the convention plugin itself like software

If build logic is critical or shared across multiple repositories:
- Write tests for custom task types/extensions if any exist.
- Use Gradle TestKit (`GradleRunner`) to create a **fixture project**, apply the plugin ID, run a build, and assert outputs.
- Test across the range of Gradle and JDK versions your team supports.
- Also test **failure cases**: missing JDK, wrong external plugin classpath, unresolved plugin ID, broken task up-to-date checks.
- Do not just test `Greeting`/`Main` Java classes and treat that as testing `company.java-conventions`; those test the app/lib, not every build logic rule.

For the section 5 lab, you can smoke-test with `:core:tasks`/`:app:test`/`:app:run`. For production plugins, TestKit provides a stronger verification layer.

## 14. Common errors and fixes

| Error/symptom | Why? | How to fix |
| --- | --- | --- |
| `Plugin id 'com.acme.java-conventions' not found` | Settings does not include `build-logic`, wrong file path, package/filename mismatch with ID. | Check `pluginManagement.includeBuild`, `src/main/kotlin/com/acme`, and `package com.acme`. |
| `Plugin [id: 'java-conventions'] not found` | Consumer uses an unpackaged ID while plugin source declares `package com.acme`. | Apply `com.acme.java-conventions`. |
| Groovy plugin does not appear | Missing `groovy-gradle-plugin`, `.gradle` file not in `src/main/groovy`. | Fix plugin-producing build source set/filename. |
| Kotlin script plugin fails to compile | Missing `kotlin-dsl`, wrong source extension, or Gradle/JDK incompatibility. | Configure the plugin build properly and read the stacktrace. |
| `plugins { id(...) version "..." }` in precompiled file errors | Precompiled `plugins` does not support `version`. | Put implementation/version in `build-logic.dependencies`. |
| `apply false` rejected | Precompiled script plugins do not support `apply false`. | Remove the request or leave the plugin only on `build-logic` classpath. |
| External plugin reports "not found" in precompiled script | Implementation is missing from **`build-logic`** classpath. | Add plugin artifact dependency in `build-logic/build.gradle.kts`. |
| External plugin version classpath conflict | Version declared inconsistently across root, plugin build, `buildSrc`, or consumer. | Establish a single clear implementation/version source and check compatibility. |
| `Unresolved reference: java` in Kotlin plugin | Java plugin not applied early via `plugins`, so accessor not generated. | Use `plugins { java }` or the typed extension API. |
| JUnit tests not discovered | Missing JUnit Jupiter/launcher or `useJUnitPlatform()`. | Put dependencies + Test config in the right convention/consumer. |
| Main class does not run | App did not apply `application` or lacks `mainClass`. | Add `plugins { application }` and `application.mainClass`. |
| `Greeting` not found | `implementation(project(":core"))` missing in `app`. | Declare the Java project dependency properly. |
| Gradle Daemon Java 21, but compiler Java 17 | Those are two different JVMs. | Usually not an error; verify the Java toolchain per task. |
| Maven Central in `build-logic`, yet consumer lacks dependencies | Plugin-building repositories differ from target Java repositories. | Put `repositories { mavenCentral() }` in the precompiled plugin or consumer. |
| `libs.plugins.*` missing in `build-logic` | Root version catalog is not automatically shared with included build. | Import catalog separately; keep external plugin classpath right. |
| `alias(libs.plugins.x)` fails in precompiled `plugins` | Version catalog aliases are not supported like project script blocks. | Use `id("x")` + implementation dependency in `build-logic`. |
| `:build-logic:build` does not exist | Different build identity, included build not wired, or different task path. | Check Settings, `projects`, and included build tasks. |
| `:app:build` does not run `:core:test` | Project dependency only pulls producer outputs needed by `app`, not full `core` tests. | Run `./gradlew test` from root or `:core:test` explicitly. |
| App cannot see plugin class at runtime | Plugin classes belong solely to the build logic classpath. | Add a real Java library dependency if the app needs the class. |
| Changing convention forces many projects to reconfigure | Build logic changed, invalidating configuration caches. | Keep plugin scopes narrow; use convention plugins instead of cross-project mutation. |
| Plugin uses Project API in task action, cache fails | Task action lacks proper input/provider declarations. | Use custom task types with typed properties and configuration-cache-safe APIs. |
| Plugin applied to modules that do not need Java | Root `subprojects` applies globally or convention is too broad. | Split conventions by module role. |

### Step-by-step debugging workflow

1. Read root `settings.gradle.kts`: is `pluginManagement.includeBuild("build-logic")` placed early enough?
2. Read `build-logic/settings.gradle.kts` and `build-logic/build.gradle.kts`: is `kotlin-dsl` or `groovy-gradle-plugin` applied properly?
3. Check filename/extension/source directory.
4. Check package declaration (Kotlin) and the plugin ID used by consumers.
5. If using external plugins, verify the implementation dependency in **`build-logic`** and `build-logic`'s repositories.
6. Run `./gradlew :build-logic:build --stacktrace` to isolate compilation errors.
7. Run `./gradlew :core:help --info` to confirm plugin application.
8. Run `./gradlew :core:tasks --all` and `:app:tasks --all` to see that Java/Application tasks are actually present.
9. Run `./gradlew :app:dependencies --configuration runtimeClasspath` to verify Java project dependencies.
10. Run `./gradlew :app:test` and `:app:run`; compare stdout against expected output.
11. If only the IDE fails, refresh the Gradle model/Wrapper and check the IDE Gradle JVM.
12. When CI fails, check paths, permissions, JDK, plugin repo/network, and credentials; never paste logs containing secrets into public tickets.

## 15. Code review checklist

- [ ] Chose the right form: precompiled script plugin, not just `apply(from)`.
- [ ] Plugin-producing build placed intentionally in `buildSrc` or included `build-logic`.
- [ ] Kotlin uses `kotlin-dsl` and `src/main/kotlin/*.gradle.kts`.
- [ ] Groovy uses `groovy-gradle-plugin` and `src/main/groovy/*.gradle`.
- [ ] Filename, package, and consumer plugin ID match accurately.
- [ ] No ID starting with `org.gradle` or overriding core plugin IDs.
- [ ] Project/Settings/init plugins have matching file suffixes and targets.
- [ ] `pluginManagement.includeBuild` is used when local plugins must resolve early via Plugin DSL.
- [ ] `includeBuild` is not confused with multi-project `include`.
- [ ] `build-logic` repositories and version catalogs are independent of the main build.
- [ ] No `version`/`apply false` inside precompiled `plugins`.
- [ ] External plugin implementations/versions live on `build-logic`'s classpath.
- [ ] Shared conventions only apply plugins that consumers genuinely need.
- [ ] Java 17 toolchain/JUnit config sits in the right precompiled plugin and has tests.
- [ ] Consumers apply plugin IDs in their own `plugins` block rather than relying on hidden root mutation.
- [ ] `tasks.withType<Test>().configureEach` is used instead of eager task configuration where appropriate.
- [ ] Task actions use declared inputs/outputs/providers for complex I/O logic.
- [ ] `:app:run` and `:app:test` were executed in a real environment prior to release.
- [ ] `build-logic` is tested independently with smoke tests or Gradle TestKit.
- [ ] Version/plugin compatibility is pinned and evaluated when upgrading the Gradle Wrapper.
- [ ] CI does not leak secrets or hard-code developer-local paths.
- [ ] Clearly documented which conventions are overridable and which policies are mandatory.

## 16. Self-check questions

1. **What is a precompiled script plugin?** A Gradle DSL script compiled by Gradle into plugin classes/metadata so it can be applied by plugin ID.
2. **How does it differ from `apply(from = "...")`?** Precompiled plugins have IDs, are compiled, and integrate early with the Plugin DSL; traditional applied scripts evaluate a file into the current script.
3. **What extension do Kotlin DSL plugins use?** `.gradle.kts` in the plugin source set.
4. **What extension do Groovy DSL plugins use?** `.gradle`.
5. **Where does `kotlin-dsl` go?** In `plugins` of the plugin-producing build (`build-logic`/`buildSrc`).
6. **Where does `groovy-gradle-plugin` go?** In the plugin-producing build for Groovy precompiled scripts.
7. **Does `includeBuild("build-logic")` add a subproject?** No, it adds a separate build.
8. **What is `pluginManagement.includeBuild` for?** Brings a local plugin build into plugin resolution before consumer `plugins` blocks.
9. **Does `buildSrc` need `includeBuild`?** No; Gradle auto-detects `buildSrc`.
10. **Where does `com.acme.java-conventions` come from?** Kotlin `package com.acme` + filename `java-conventions.gradle.kts`.
11. **Does changing Java package `demo.core` change the plugin ID?** No.
12. **Can a Groovy consumer apply a plugin written in Kotlin DSL?** Yes, via its ID.
13. **Can a Kotlin consumer apply a plugin written in Groovy DSL?** Yes, via its ID.
14. **Can `version "x"` be used inside precompiled `plugins`?** No.
15. **Can `apply false` be used inside precompiled `plugins`?** No.
16. **Where does an external plugin's version go?** On the implementation/classpath dependency of the plugin-producing build.
17. **Does `repositories` in `build-logic` automatically add Maven Central to `app`?** No.
18. **What is required for `java { toolchain ... }` to have a typed accessor?** Applying the Java plugin early in precompiled `plugins`, or using the typed extensions API.
19. **Does `:app:build` automatically run `:core:test`?** Not just from the app dependency; run root `test` if both test suites are needed.
20. **Are plugin classes automatically on the app's runtime classpath?** No.
21. **What does `configureEach` help with?** Reduces eager task configuration and supports tasks registered later.
22. **Which command set tests the plugin end-to-end?** `:build-logic:build`, `:core:tasks`, `:app:test`, `:app:run`.
23. **Why use TestKit for build logic?** Tests applying plugins and configuring tasks inside a real fixture Gradle build.
24. **When should you extract to a binary plugin/custom task class?** When plugin logic is complex, needs typed inputs/outputs, extensive testing, or multi-build publishing.
25. **If two modules apply the convention, do they share a single Test task?** No, the plugin configures **each Project's own** Test tasks.

## 17. Official Gradle documentation

- [Gradle — Pre-compiled Script Plugins](https://docs.gradle.org/current/userguide/implementing_gradle_plugins_precompiled.html): source files/IDs/packages, Project/Settings/Gradle targets, extensions, external plugins, `version`/`apply false` restrictions.
- [Gradle — Implementing Plugins](https://docs.gradle.org/current/userguide/implementing_gradle_plugins.html): tradeoffs of script, precompiled script, and binary plugins.
- [Gradle — Groovy Gradle Plugin](https://docs.gradle.org/current/userguide/groovy_gradle_plugin.html): `groovy-gradle-plugin`, `src/main/groovy`, plugin adapters/compilation tasks.
- [Gradle — Sharing Build Logic](https://docs.gradle.org/current/userguide/sharing_build_logic_between_subprojects.html): `buildSrc`, `build-logic` included builds, convention plugins vs cross-project configuration.
- [Gradle — Convention Plugins](https://docs.gradle.org/current/userguide/implementing_gradle_plugins_convention.html): how to organize conventions.
- [Gradle — Writing Plugins](https://docs.gradle.org/current/userguide/writing_plugins.html): precompiled scripts, binary plugins, and testing.
- [Gradle — Kotlin DSL](https://docs.gradle.org/current/userguide/kotlin_dsl.html): `.gradle.kts`, type-safe accessors, script compilation.
- [Gradle — Version Catalogs](https://docs.gradle.org/current/userguide/version_catalogs.html): catalogs across builds and plugin alias limitations.
- [Gradle — Composite Builds](https://docs.gradle.org/current/userguide/composite_builds.html): `pluginManagement.includeBuild`/`includeBuild`, identity, and task addressing.
- [Gradle — TestKit](https://docs.gradle.org/current/userguide/test_kit.html): integration tests for Gradle plugins with `GradleRunner`.
- [Gradle — Task Configuration Avoidance](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html): `tasks.register` and `configureEach`.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): task actions, build logic, and restrictions.