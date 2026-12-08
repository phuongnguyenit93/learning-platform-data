# `buildSrc` in Gradle: Structure, Dependencies, and Build Impact

## 1. What is `buildSrc` and when should it be used?

When a Gradle repository has multiple modules, build scripts often repeat the same Java toolchain, compiler options, test tasks, publishing, or quality check configurations. Copy-pasting across `app/build.gradle.kts`, `lib/build.gradle.kts`, and many other modules forces every upgrade to touch multiple places and easily leaves some modules with inconsistent policies without anyone noticing.

**`buildSrc`** is a special directory at the **root of a Gradle build**. When Gradle detects a `buildSrc/` directory, it treats it as an **implicitly managed independent build**, compiles code and precompiled scripts there before any **project build scripts** of the main build need them, and puts the output onto the build-script classpath. As a result, you can:

- Centralize Java/Kotlin/Groovy helper classes used by Gradle scripts in one place.
- Create custom task types and plugin implementations.
- Define **precompiled script convention plugins** so subprojects apply them by a short plugin ID.
- Write unit tests or Gradle TestKit tests for build logic like a normal Gradle project.
- Reduce configuration duplication and avoid `subprojects { ... }` implicitly mutating every project.

Example:

```text
workspace/
├── settings.gradle.kts
├── build.gradle.kts
├── buildSrc/
│   ├── build.gradle.kts
│   └── src/main/kotlin/
│       └── java-conventions.gradle.kts
├── app/
│   ├── build.gradle.kts
│   └── src/main/java/...
└── lib/
    ├── build.gradle.kts
    └── src/main/java/...
```

The file `buildSrc/src/main/kotlin/java-conventions.gradle.kts`, when `buildSrc` applies the `kotlin-dsl` plugin, is compiled by Gradle into a plugin with ID `java-conventions`. Modules can use:

```kotlin
plugins {
    id("java-conventions")
}
```

without **having to add `includeBuild("buildSrc")`** in root Settings. This is an important difference from an ordinary included build such as `build-logic`.

**Important limitation:** `buildSrc` contains **logic used to build the project**, not runtime source code for the application. Classes from `buildSrc` are placed on the Gradle scripts' classpath, **not automatically added to the Java application's `compileClasspath` or `runtimeClasspath`**.

### Learning objectives

You will learn the structure of `buildSrc`, auto-detection/compilation mechanics, Gradle classpaths, isolated repositories/dependencies/version catalogs, how to use a Java 17 helper, how to create Kotlin and Groovy convention plugins, impacts on Configuration Cache/incremental builds/classloaders, how to test `buildSrc`, common pitfalls, and when to migrate to an included build `build-logic`.

## 2. `buildSrc` is not an ordinary subproject

Distinguish three kinds of components:

| Kind | How it joins the build | Purpose |
| --- | --- | --- |
| `:app`, `:lib` | `include(":app", ":lib")` in root Settings. | Modules producing application/library artifacts. |
| `buildSrc/` | Auto-detected by Gradle at the root. | Produces compiled build logic classes/plugins for project scripts. |
| `build-logic/` | Explicitly declared with `includeBuild(...)`, usually in `pluginManagement`. | Included build providing versioned/structured plugins with clearer classpath scope. |

Because it is a **separate build**, `buildSrc` can contain:
- `buildSrc/build.gradle.kts` or `buildSrc/build.gradle`.
- `buildSrc/settings.gradle.kts`/`settings.gradle` if separate Settings are needed.
- `src/main/java`, `src/main/kotlin`, `src/main/groovy` depending on plugins.
- `src/main/resources` for resource metadata.
- `src/test/java` or `src/test/kotlin` and equivalents for testing build logic.
- Its own repositories, plugins, dependencies, sourceSets, and tasks.

It is **not** declared with `include(":buildSrc")` in the main build's Settings. If you place `buildSrc` in a folder that is not the root of the running build, it does not become shared build logic just because of its name. For clarity across builds, use an included build.

### 2.1. Simplified lifecycle

When running `./gradlew :app:run`:

1. Gradle launches using the appropriate Gradle Wrapper/JVM and processes Settings.
2. Gradle detects `buildSrc`, configures the build logic, and compiles or fetches outputs/cache as needed.
3. Classes/plugins from `buildSrc` are added to the classpath of root/subproject **build scripts**.
4. Main build scripts are configured; modules can import helpers or apply plugins from `buildSrc`.
5. Gradle builds the task graph and executes the tasks required to build/test/run the app.

Do not interpret this as "Gradle always recompiles all of `buildSrc` on every run." Incremental compilation, up-to-date checks, and caching can avoid work when inputs have not changed. However, when **`buildSrc` code or dependencies** change, Gradle must reconsider multiple layers because the classpath of project build scripts has changed.

### 2.2. `buildSrc` cannot act as a Settings plugin automatically

In modern Gradle builds, `buildSrc` compiled code is made available to **project build scripts**. Do not rely on it to resolve a plugin used immediately inside **root `settings.gradle.kts`** before `buildSrc` is prepared. For Settings plugins, the cleaner approach is a published plugin or a plugin-producing included build declared in `pluginManagement { includeBuild("...") }`.

## 3. What kinds of build logic can be shared?

**Helper class:** A Java/Kotlin helper that validates formats, enforces naming conventions, builds IDs, or computes file paths called by scripts. Easy to test, though if every module still repeats task/plugin configuration it does not replace a convention plugin.

**Precompiled script plugin:** A `*.gradle.kts` or `*.gradle` file in a plugin source set, compiled by Gradle into a plugin whose ID is derived from filename/package. Well suited for Java conventions, test settings, publishing defaults, and simple declarative logic.

**Binary Gradle plugin:** A class implementing `Plugin<Project>`, with extensions, task types using `Property<T>`, work actions, validation, and tests. Suited for complex build logic, typed API requirements, or sharing across multiple repositories.

All three can live inside `buildSrc`. At larger scale, **Gradle Best Practices** currently recommends preferring an included build `build-logic` for reusable plugins and conventions due to better classloader/dependency boundaries.

## 4. Demo A — Java 17 helper class in `buildSrc`

First, create a project **with no external dependencies**, using `buildSrc` to provide a Java class to a Gradle script. Demo A is independent of Demo B later on; do not combine both `buildSrc` configurations in the same project without intentionally redesigning it.

### 4.1. File layout

```text
buildsrc-helper-lab/
├── settings.gradle.kts
├── build.gradle.kts
├── buildSrc/
│   ├── build.gradle.kts
│   └── src/main/java/demo/build/BuildText.java
└── app/
    ├── build.gradle.kts
    └── src/main/java/demo/app/Main.java
```

**`settings.gradle.kts`:**

```kotlin
rootProject.name = "buildsrc-helper-lab"
include(":app")
```

Root `build.gradle.kts` can be empty if root needs no plugins/tasks. Do not add `include(":buildSrc")`: Gradle auto-detects the special directory.

### 4.2. `buildSrc/build.gradle.kts`

```kotlin
plugins {
    `java-library`
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}
```

The Java Library plugin compiles Java code in `buildSrc/src/main/java`. Since the example only uses the Java standard library, `buildSrc` does not need to declare `repositories`/`dependencies`. Setting Java toolchain 17 **for `buildSrc`** does not automatically set Java 17 for every application module.

### 4.3. `buildSrc/src/main/java/demo/build/BuildText.java`

```java
package demo.build;

import java.util.Locale;
import java.util.Objects;

public final class BuildText {
    private BuildText() {
    }

    public static String label(String module, int javaVersion) {
        String normalized = Objects.requireNonNull(module)
            .strip()
            .toUpperCase(Locale.ROOT);
        return normalized + ":JAVA" + javaVersion;
    }

    public static void main(String[] args) {
        System.out.println(label(" demo ", 17));
    }
}
```

This is valid Java 17 code that compiles and runs **without Gradle**:

```bash
mkdir -p manual-out
javac --release 17 -d manual-out buildSrc/src/main/java/demo/build/BuildText.java
java -cp manual-out demo.build.BuildText
```

**Exact** stdout:

```text
DEMO:JAVA17
```

`javac --release 17` enforces the class's Java language/bytecode/API level. Compiling with `javac` does not prove Gradle detected `buildSrc`, though; the next step uses the class directly inside `app/build.gradle.kts`.

### 4.4. `app/build.gradle.kts`

```kotlin
import demo.build.BuildText

plugins {
    id("application")
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

application {
    mainClass.set("demo.app.Main")
}

tasks.register("printBuildLabel") {
    group = "help"
    description = "Print a label using buildSrc class"
    doLast {
        println(BuildText.label(" app ", 17))
    }
}
```

**`app/src/main/java/demo/app/Main.java`:**

```java
package demo.app;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println("APP_RUNTIME=" + Runtime.version().feature());
    }
}
```

Run:

```bash
./gradlew -q :app:printBuildLabel
./gradlew -q :app:run
```

Stdout of **`printBuildLabel`**:

```text
APP:JAVA17
```

Stdout of **`:app:run`** when using a Java 17 launcher:

```text
APP_RUNTIME=17
```

These two lines come from two different contexts:
- `BuildText` belongs to build logic, used by Gradle scripts/tasks.
- `demo.app.Main` belongs to application code, running in the `run` task's Java process.

If you add `import demo.build.BuildText;` to `app/src/main/java/demo/app/Main.java`, the app's `JavaCompile` **will not automatically see the class** just because it exists in `buildSrc`. To share runtime classes, extract that logic into a Java library module and declare the appropriate `implementation(project(":..."))`, instead of reverse-depending on `buildSrc`.

### 4.5. Groovy DSL alternative for Demo A

Keep the Java classes unchanged. Replace `settings.gradle.kts` with **`settings.gradle`**:

```groovy
rootProject.name = 'buildsrc-helper-lab'
include 'app'
```

Replace `buildSrc/build.gradle.kts` with **`buildSrc/build.gradle`**:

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

**`app/build.gradle`**:

```groovy
import demo.build.BuildText

plugins {
    id 'application'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

application {
    mainClass = 'demo.app.Main'
}

tasks.register('printBuildLabel') {
    group = 'help'
    description = 'Print a label using buildSrc class'
    doLast {
        println BuildText.label(' app ', 17)
    }
}
```

Stdout remains `APP:JAVA17` and `APP_RUNTIME=17` in a matching Java 17 environment. Kotlin DSL and Groovy DSL are **two distinct build script options**, not two snippets pasted into the same file.

## 5. Demo B — convention plugin to share Java 17 configuration

A helper class is good for reusing algorithms, but you may still have to copy many task/plugin configuration blocks. Convention plugins solve this better. Demo B has `:lib` and `:app`, both applying a shared `java-conventions`.

### 5.1. Structure

```text
buildsrc-convention-lab/
├── settings.gradle.kts
├── buildSrc/
│   ├── build.gradle.kts
│   └── src/main/kotlin/java-conventions.gradle.kts
├── lib/
│   ├── build.gradle.kts
│   └── src/main/java/demo/Greeting.java
└── app/
    ├── build.gradle.kts
    └── src/main/java/demo/Main.java
```

**`settings.gradle.kts`:**

```kotlin
rootProject.name = "buildsrc-convention-lab"
include(":lib", ":app")
```

### 5.2. `buildSrc/build.gradle.kts`

```kotlin
plugins {
    `kotlin-dsl`
}

repositories {
    gradlePluginPortal()
}
```

`kotlin-dsl` supports developing Kotlin-based Gradle build logic and handles compiling `*.gradle.kts` precompiled script plugins in `src/main/kotlin`. `buildSrc` repositories are declared for **this separate build**; if CI restricts network access, use the corresponding approved mirror/cache.

### 5.3. `buildSrc/src/main/kotlin/java-conventions.gradle.kts`

```kotlin
plugins {
    `java-library`
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}
```

Gradle compiles the precompiled plugin with ID **`java-conventions`** inferred from the filename. The plugin applies `java-library` and Java toolchain 17. You do not need to declare `gradlePlugin { plugins {...} }` just to generate an ID for a precompiled script plugin.

Compiler encoding and target can be added centrally:

```kotlin
// Optional addition at the bottom of java-conventions.gradle.kts if needed.
import org.gradle.api.tasks.compile.JavaCompile

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
    options.release.set(17)
}
```

This is an **illustrative supplementary snippet**: imports in a real script file should be placed at the top of the file, before `plugins`. With toolchain 17, `--release 17` fits; when using other compiler/toolchain versions, check compatibility targets. This snippet is not required to run the basic lab.

### 5.4. `lib/build.gradle.kts` and Java library

```kotlin
plugins {
    id("java-conventions")
}
```

**`lib/src/main/java/demo/Greeting.java`:**

```java
package demo;

public final class Greeting {
    private Greeting() {
    }

    public static String message(String name) {
        return "Hello, " + name.strip() + "!";
    }
}
```

Module `lib` receives the `java-library` plugin and Java 17 toolchain from the convention. The configuration is not repeated in `lib/build.gradle.kts`.

### 5.5. `app/build.gradle.kts` and Java application

```kotlin
plugins {
    id("application")
    id("java-conventions")
}

dependencies {
    implementation(project(":lib"))
}

application {
    mainClass.set("demo.Main")
}
```

**`app/src/main/java/demo/Main.java`:**

```java
package demo;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(Greeting.message(" Gradle "));
        System.out.println("runtime.major=" + Runtime.version().feature());
    }
}
```

`implementation(project(":lib"))` brings production classes from `:lib` into the app. **`buildSrc` does not do this.** The `application` plugin provides the `run` task; the convention provides `java-library` and the Java toolchain.

### 5.6. Run and verify

```bash
./gradlew -q javaToolchains
./gradlew :lib:compileJava :app:compileJava
./gradlew -q :app:run
```

**Application** stdout when the launcher is Java 17:

```text
Hello, Gradle!
runtime.major=17
```

Gradle task logs, repository resolution, and `javaToolchains` output will vary by environment. Do not memorize a fixed long Gradle output; only the two `System.out.println` lines above are deterministic output from the Java code.

You can compile both classes manually with JDK 17 once the files are created:

```bash
mkdir -p out
javac --release 17 -d out \
  lib/src/main/java/demo/Greeting.java \
  app/src/main/java/demo/Main.java
java -cp out demo.Main
```

If the `java` command uses JDK/JRE 17, stdout will likewise consist of the two lines above. If the runtime on `PATH` is Java 21, the second line will be `runtime.major=21`; therefore, **Gradle's Java toolchain and the `PATH` runtime are not the same concept**.

### 5.7. Groovy DSL for the convention plugin

Keep the Java sources unchanged. Use **`settings.gradle`**:

```groovy
rootProject.name = 'buildsrc-convention-lab'
include 'lib', 'app'
```

Use **`buildSrc/build.gradle`**:

```groovy
plugins {
    id 'groovy-gradle-plugin'
}

repositories {
    gradlePluginPortal()
}
```

**`buildSrc/src/main/groovy/java-conventions.gradle`**:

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

**`lib/build.gradle`**:

```groovy
plugins {
    id 'java-conventions'
}
```

**`app/build.gradle`**:

```groovy
plugins {
    id 'application'
    id 'java-conventions'
}

dependencies {
    implementation project(':lib')
}

application {
    mainClass = 'demo.Main'
}
```

`groovy-gradle-plugin` compiles `*.gradle` scripts in `src/main/groovy` into precompiled plugins; Kotlin uses `kotlin-dsl` and `*.gradle.kts` in `src/main/kotlin`. In both cases, the `java-conventions` plugin ID and application behavior are the same.

## 6. From helper to convention plugin: pros and cons

A helper like `BuildText.label` helps reuse algorithms, yet every module may still duplicate `java { toolchain { ... } }` or `tasks.test { ... }` blocks.

Convention plugins:
- Package **configuration** that can be applied by plugin ID.
- Keep scripts short and make it obvious which policies a module obeys.
- Allow single-place updates when changing toolchain/test settings.
- Easily support dedicated tests and IDE assistance.
- Reduce the need for sprawling `allprojects { ... }`/`subprojects { ... }` blocks.

However, split plugins by actual role. Libraries and applications may differ in Java targets, test suites, or artifact packaging. Android/Kotlin/Scala/native builds have their own settings. Do not force one "super-conventions" plugin onto every module when its scope does not fit.

## 7. Dependencies of `buildSrc`: the most important classpath boundary

**`buildSrc` dependencies belong to the build logic classpath**, not the production runtime classpath.

Suppose `buildSrc/build.gradle.kts` has:

```kotlin
plugins {
    `kotlin-dsl`
}

repositories {
    gradlePluginPortal()
    mavenCentral()
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.17.0")
}
```

Now Kotlin/Java code inside **`buildSrc`** can call Commons Lang3 if source/APIs are compatible. However, Java source in `app/src/main/java` **does not automatically get** `org.apache.commons.lang3.StringUtils`.

For the app to use Commons Lang3 at runtime, declare it in **`app/build.gradle.kts`**:

```kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.17.0")
}
```

Both dependencies share coordinates but are resolved in **two different builds/contexts**. One build uses the helper in the configuration phase; the other uses the library inside the application. Do not confuse `buildSrc` with the app's `src/main/java`.

### 7.1. Three classpaths to remember

| Classpath | What does it contain? | Who uses it? |
| --- | --- | --- |
| `buildSrc` compile/runtime classpaths | Gradle API, Kotlin/Groovy runtime per plugin, external build logic libraries. | Compiling and running classes/plugins inside `buildSrc`. |
| Project build-script classpath | Gradle DSL/Plugins, compiled `buildSrc` outputs/deps exposed by Gradle. | Configuring `app`/`lib` tasks, repositories, plugins. |
| Production app compile/runtime classpaths | `implementation`, `api`, `runtimeOnly`, and project dependencies. | `javac`/Java application/test processes. |

Gradle documentation makes clear that `buildSrc` outputs are placed on the classpath of project build scripts; **that does not mean those classes end up inside the application JAR**.

### 7.2. Classloader risks and dependency version conflicts

Because `buildSrc` classes/dependencies appear broadly on script classpaths, version conflicts can arise between plugin JARs, the Gradle API, and libraries pulled in by `buildSrc`. Symptoms such as `NoSuchMethodError` or `ClassNotFoundException` during the **Gradle configuration phase** are not necessarily related to production dependencies.

A dependency added "for convenience" to `buildSrc` can force many scripts to re-resolve their classpaths or conflict with another plugin. Keep `buildSrc` dependencies small, versioned, and tested; do not copy the app's `implementation` list into `buildSrc`.

## 8. `buildSrc` repositories are not automatically inherited from root

Root `settings.gradle.kts` might say:

```kotlin
dependencyResolutionManagement {
    repositories {
        mavenCentral()
    }
}
```

However, `buildSrc` is a separate build. Do not assume it always gets the root's exact repositories, `pluginManagement`, credentials, or version catalogs. If `buildSrc` needs external plugins/libraries, configure them properly inside **`buildSrc`**:

```kotlin
// buildSrc/settings.gradle.kts
pluginManagement {
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}

dependencyResolutionManagement {
    repositories {
        mavenCentral()
    }
}
```

The example uses public repositories for ease of learning; enterprise CI can substitute internal mirrors and managed credentials. Never commit tokens/passwords to Git.

**Recognizing the error:** If main `implementation(...)` resolves fine while `buildSrc:compileKotlin` fails with `Could not resolve...`, check **`buildSrc` repositories/dependencies** instead of modifying the app's repositories.

## 9. Does the root version catalog automatically appear in `buildSrc`?

**No.** Root's `gradle/libs.versions.toml` is imported by Gradle under the main build's Settings, whereas `buildSrc` has its own Settings. To share the catalog, declare it in **`buildSrc/settings.gradle.kts`**:

```kotlin
dependencyResolutionManagement {
    versionCatalogs {
        create("libs") {
            from(files("../gradle/libs.versions.toml"))
        }
    }
}
```

Assuming the TOML file contains the matching alias, `buildSrc/build.gradle.kts` can then use the catalog to declare dependencies:

```kotlin
dependencies {
    implementation(libs.commons.lang3)
}
```

This is a **conditional** snippet that will not run if the `commons-lang3` alias is not yet in the TOML file. When `buildSrc` has its own `gradle/libs.versions.toml`, take care not to create duplicate catalog definitions.

### 9.1. Plugin aliases in precompiled scripts

A common point of confusion: inside `plugins { ... }` of a **precompiled script plugin**, using `alias(libs.plugins.somePlugin)` does not work like the root project's `plugins` block. Per Gradle Version Catalog documentation, precompiled script plugins cannot access plugin catalog aliases directly in that block.

The recommended approach when applying an external plugin:

1. Declare the **plugin implementation artifact** as an `implementation` dependency of `buildSrc`.
2. Apply the **plugin ID without a version** in the precompiled script plugin.

Illustrative example from Gradle docs (not a complete Docker lab):

```kotlin
// buildSrc/build.gradle.kts
plugins {
    `kotlin-dsl`
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("com.bmuschko:gradle-docker-plugin:6.4.0")
}
```

```kotlin
// buildSrc/src/main/kotlin/docker-conventions.gradle.kts
plugins {
    id("com.bmuschko.docker-remote-api")
}
```

The external plugin's version lives in the **`buildSrc` dependency declaration**; `plugins { id(...) }` in the precompiled plugin only applies the plugin. `6.4.0` is an example version from documentation, **not an assertion that this plugin is the latest or compatible with every Gradle version**.

## 10. Testing `buildSrc` as a separate build

You can write unit tests for helper classes or TestKit tests for convention/binary plugin behavior. One detail to remember: **running root `check` does not automatically run all separate unit tests inside `buildSrc`**. `buildSrc` code must be compiled for the main build to use it, yet teams should maintain a separate QA gate for build logic.

### 10.1. Standalone Java 17 smoke test

Based on `BuildText.java` from Demo A, create a **`BuildTextCheck.java`** file at the root (to test the Java class, not an automated JUnit test):

```java
import demo.build.BuildText;

public final class BuildTextCheck {
    private BuildTextCheck() {
    }

    public static void main(String[] args) {
        String actual = BuildText.label(" api ", 17);
        if (!"API:JAVA17".equals(actual)) {
            throw new AssertionError(actual);
        }
        System.out.println("BUILD_LOGIC_TEST_OK");
    }
}
```

Commands:

```bash
mkdir -p test-out
javac --release 17 -d test-out \
  buildSrc/src/main/java/demo/build/BuildText.java \
  BuildTextCheck.java
java -cp test-out BuildTextCheck
```

Stdout:

```text
BUILD_LOGIC_TEST_OK
```

This is a manual Java test for the algorithm, **with no Gradle/JUnit task**. When developing production `buildSrc`, place JUnit tests under `buildSrc/src/test/java` and configure `buildSrc`'s test dependencies:

```kotlin
// Add to buildSrc/build.gradle.kts alongside the active test plugin.
repositories {
    mavenCentral()
}

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher:1.11.4")
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

Once valid test sources exist, CI can run:

```bash
./gradlew -p buildSrc test
./gradlew -p buildSrc check
```

Those are **tests of the `buildSrc` build**, not `:app:test`. Likewise, with an included build `build-logic`, you should run the included build's own tests.

### 10.2. Gradle TestKit for plugin behavior

If a convention plugin needs to guarantee task configuration, plugin application, or generated outputs, JUnit tests checking only helpers may not be enough. Gradle TestKit creates a temporary build and invokes `GradleRunner` to test the plugin as a consumer would use it; you can assert task outcomes/output.

TestKit must be configured in the plugin development project (usually with `java-gradle-plugin`), using a temporary directory and compatible Gradle version/test configuration. **Do not treat a passing `BuildText.main` as passing a full convention plugin functional test.**

## 11. Impact on the configuration phase and build performance

**Gradle Best Practices** documentation recommends preferring included `build-logic` for large build logic because `buildSrc` has a broad classpath scope. A change in `buildSrc` can affect the configuration of **many modules**, even modules that do not directly use the edited helper.

However, distinguish the layers:

| Layer | How might a `buildSrc` change affect it? |
| --- | --- |
| `buildSrc` compilation | When source/dependency inputs change, `buildSrc` tasks may recompile or pull from cache. |
| Kotlin/Groovy build scripts | Compiled script classpath changes, potentially requiring recompilation/reconfiguration. |
| Configuration Cache | `buildSrc` sources/build scripts/intermediate outputs are configuration inputs and can invalidate cache entries. |
| Task graph/configuration time | A cache miss forces project configuration to run again. |
| `:app:compileJava`/`:lib:test` | Task inputs/up-to-date checks are independent; **not every task is guaranteed to rerun** just because `buildSrc` changed. |

**Do not overstate it:** claiming "Every `buildSrc` change forces Gradle to recompile all Java code" is inaccurate. The biggest issue is **script classpath/configuration invalidation scope**. A build with many modules/plugins can spend significant configuration time even when compilation/test outputs remain `UP-TO-DATE`.

### 11.1. Example of wide impact

A monorepo has 80 modules, while a `buildSrc` helper is only called in 3 modules. When editing the helper:
- `buildSrc` compile output changes.
- Project scripts sharing the `buildSrc` classpath may lose cache reuse.
- Many modules may have to be reconfigured.
- `JavaCompile` tasks whose inputs did not change can still remain `UP-TO-DATE`.

If the helper is moved into a plugin in an included build and only the 3 modules apply that plugin, the classpath/build invalidation scope **may be smaller**. Improvement is not guaranteed in every case; measure on the actual project.

### 11.2. Configuration Cache vs Build Cache

| Cache | Function |
| --- | --- |
| **Configuration Cache** | Stores/reuses configuration state and the task graph when inputs do not change. |
| **Build Cache** | Stores/reuses outputs of cacheable tasks when input hashes match. |
| **Incremental compilation** | Compiles affected sources instead of everything when the compiler has enough info. |
| **Dependency cache** | Stores resolved module artifacts/metadata. |

Do not see `FROM-CACHE` in output and conclude the Configuration Cache was reused; the two caches have separate conditions and logs. Nor should you disable all caching to "fix" plugin invalidation before finding the root cause.

## 12. Checking Configuration Cache with `buildSrc`

Run twice:

```bash
./gradlew :app:run --configuration-cache
./gradlew :app:run --configuration-cache
```

If the build logic meets requirements and no inputs change, on the second run Gradle may report **configuration cache reused**. After editing `buildSrc` sources, the entry may be invalidated because Gradle tracks `buildSrc` as a configuration input.

In current Gradle versions, it can be enabled via `org.gradle.configuration-cache=true` in `gradle.properties`, though the lab only needs the flag. **Do not hard-code Gradle stdout**, because cache state, Gradle version, and machine differ.

### 12.1. Custom tasks need the Property/Provider API

In good build logic, task inputs/outputs should be declared with Gradle APIs like `@Input`, `@OutputFile`, `Property<String>`, and `RegularFileProperty`. Do not hold references to `Project` or script instances in task actions and expect Configuration Cache to serialize them safely.

**Conceptual Java custom task type example**:

```java
package demo.build;

import org.gradle.api.DefaultTask;
import org.gradle.api.provider.Property;
import org.gradle.api.tasks.Input;
import org.gradle.api.tasks.TaskAction;

public abstract class PrintLabelTask extends DefaultTask {
    @Input
    public abstract Property<String> getLabel();

    @TaskAction
    public void run() {
        System.out.println(getLabel().get());
    }
}
```

**This code requires the Gradle API classpath**, not a program compilable with `javac` using only the JDK. To host Java Gradle plugin/task types, `buildSrc` can apply the `java-gradle-plugin` plugin or configure the appropriate Gradle API dependency; Demo A earlier did not need the Gradle API because it only used the Java standard library.

Once the type is on the script classpath, it can be registered:

```kotlin
import demo.build.PrintLabelTask

tasks.register<PrintLabelTask>("printGreeting") {
    label.set("HELLO_FROM_BUILDSRC")
}
```

When properly registered and executed:

```text
HELLO_FROM_BUILDSRC
```

`@Input Property` lets Gradle track state and serialize task configuration. Conversely, code like:

```kotlin
tasks.register("badTask") {
    doLast {
        println(project.name)
    }
}
```

can violate Configuration Cache because the task action references `Project` at execution time. Assign the project name to a task property at configuration time and read only `Property` inside `@TaskAction`.

### 12.2. Reading environment, external processes, and files

If build logic reads environment/version/commit data:
- Use `providers.gradleProperty("...")`, `providers.environmentVariable("...")`, and `providers.fileContents(...)` where appropriate.
- For external processes in the configuration phase, consider `ValueSource` or passing data from CI as a build property with input tracking.
- Do not run unexpected shell/network calls at configuration time if they can be deferred to task execution.
- Do not print credentials/secrets to task logs or embed them into output artifacts.

Configuration Cache tracks many kinds of inputs, yet plugins/tasks must still obey its rules. When errors are reported, fix the logic causing unsafe serialization or tracking; do not make `--configuration-cache-problems=warn` a permanent policy just to get a green build.

## 13. Why does Gradle recommend an included build `build-logic` in large projects?

Current Gradle Best Practices states that an **included build**, commonly named `build-logic`, is the preferred way to organize reusable build logic in large projects. `buildSrc` is convenient for prototyping, with several tradeoffs:

1. Compiled outputs/dependencies of `buildSrc` appear widely on project script classpaths, increasing invalidation.
2. Classloaders and dependency resolution of `buildSrc` have subtle differences from included plugin builds.
3. Hard to split multiple convention plugins into separate classpaths attached per module need.
4. Build logic settings/credentials/dependencies can be mistaken for root build config.
5. Does not naturally produce a versioned plugin artifact for sharing across repositories.
6. Using plugins inside Settings may require different `pluginManagement` mechanics than `buildSrc`.
7. Build logic code without clear tests/ownership easily becomes an unmaintainable "implicit utility library."

**That does not mean `buildSrc` has been removed or forbidden.** For a small repo with one convention plugin, few changes, and fast CI, `buildSrc` can be a simple, effective choice. Decide based on requirements and actual profiling.

### 13.1. Comparison table

| Criterion | `buildSrc` | Included build `build-logic` |
| --- | --- | --- |
| Registration in root Settings | Auto-detected by name at root. | Requires `includeBuild` or `pluginManagement.includeBuild`. |
| Script classpath | `buildSrc` output available to root/subproject scripts. | Plugin classpath attached where the plugin is applied. |
| Invalidation scope | Can be wide when `buildSrc` changes. | Can be narrower with granular plugins/modules. |
| Dependency/Version Catalog | `buildSrc`'s own. | Included build's own. |
| Unit/TestKit tests | Can be written in `buildSrc`. | Can be written in the included build. |
| Sharing outside repo | Usually requires copying/refactoring/publishing. | Easier to extract plugin package for reuse across builds. |
| Simple prototyping | Very convenient. | More setup. |

## 14. Migrating from `buildSrc` to a `build-logic` included build

Keep the convention plugin from Demo B, but move it into an explicit included build:

```text
buildsrc-convention-lab/
├── settings.gradle.kts
├── build-logic/
│   ├── settings.gradle.kts
│   ├── build.gradle.kts
│   └── src/main/kotlin/java-conventions.gradle.kts
├── lib/
│   ├── build.gradle.kts
│   └── src/main/java/demo/Greeting.java
└── app/
    ├── build.gradle.kts
    └── src/main/java/demo/Main.java
```

**Root `settings.gradle.kts`**:

```kotlin
pluginManagement {
    includeBuild("build-logic")

    repositories {
        gradlePluginPortal()
    }
}

rootProject.name = "buildsrc-convention-lab"
include(":lib", ":app")
```

**`build-logic/settings.gradle.kts`**:

```kotlin
rootProject.name = "build-logic"
```

**`build-logic/build.gradle.kts`**:

```kotlin
plugins {
    `kotlin-dsl`
}

repositories {
    gradlePluginPortal()
}
```

**`build-logic/src/main/kotlin/java-conventions.gradle.kts`**:

```kotlin
plugins {
    `java-library`
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}
```

`app/build.gradle.kts` and `lib/build.gradle.kts` **keep** `id("java-conventions")` unchanged. The plugin is resolved via `pluginManagement.includeBuild("build-logic")`.

### 14.1. Why use `pluginManagement.includeBuild`?

Included builds serve several roles (developing libraries together, composing repositories, sharing plugins). When a build **provides plugins used in `plugins { ... }`**, declaring it inside `pluginManagement` of root Settings clearly signals plugin resolution. For Settings plugins applied right inside the Settings file, this is especially important.

**Do not add `includeBuild("buildSrc")`** to "optimize" `buildSrc`. With a new included build, the name and path `build-logic` must match the real directory tree.

### 14.2. Migration trap: helper classes lose direct importability

An easy-to-miss point: with `buildSrc`, project build scripts could import `demo.build.BuildText` **directly**. When moving that class into included build `build-logic`, the class **is no longer automatically on the script classpath** of every module. Only plugin outputs resolved/applied through the plugin mechanism are exposed per contract.

Therefore, if multiple scripts call static helpers, convert that behavior into a convention plugin/extension/task type API or declare an appropriate plugin classpath. Do not simply move the folder and assume imports will still compile.

### 14.3. Practical migration roadmap

1. Inventory convention plugins and helpers in `buildSrc`.
2. Group them by role: Java library/application/test/publish.
3. Create `build-logic` with its own Settings, plugin build, repositories, and dependencies.
4. Move precompiled plugins into `src/main/kotlin` or `src/main/groovy`.
5. Declare `pluginManagement.includeBuild("build-logic")` at the root.
6. Keep or update plugin IDs in modules to point to the right plugin.
7. Convert direct helper imports into plugin/extension APIs where needed.
8. Run `buildSrc`/plugin tests, Java compile/test, and CLI smoke tests.
9. Measure performance/configuration-cache reuse before and after.
10. Avoid keeping two plugins with the same ID in both `buildSrc` and `build-logic` because resolution/ownership will be ambiguous.

### 14.4. Groovy included build equivalent

**Root `settings.gradle`**:

```groovy
pluginManagement {
    includeBuild('build-logic')

    repositories {
        gradlePluginPortal()
    }
}

rootProject.name = 'buildsrc-convention-lab'
include 'lib', 'app'
```

**`build-logic/build.gradle`**:

```groovy
plugins {
    id 'groovy-gradle-plugin'
}

repositories {
    gradlePluginPortal()
}
```

**`build-logic/src/main/groovy/java-conventions.gradle`**:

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

Groovy project build scripts still use `plugins { id 'java-conventions' }`. This is a different structure from `buildSrc`, even though the source convention logic is the same.

## 15. Impact on CI, Gradle Wrapper, and development environments

A team using `buildSrc` should manage two JDK layers:
- **JVM running Gradle**: must be compatible with the Gradle Wrapper/plugins.
- **Toolchains of `buildSrc` and application tasks**: governed by each build/module's `java.toolchain`.

Nothing guarantees `buildSrc` and the app automatically share the same Java toolchain unless configured. With Kotlin DSL `buildSrc`, Kotlin/Gradle API versions are managed by `kotlin-dsl`/the Gradle distribution and should be checked for plugin/Gradle/JDK compatibility before upgrading.

CI should:
- Use the repository's Gradle Wrapper.
- Install or provision required JDK toolchains.
- Test build logic **separately**: `./gradlew -p buildSrc check` when using `buildSrc`, or the included build's tests.
- Run main app/library `check` and integration tests per policy.
- Run `--configuration-cache` in a test workflow when the project wants to leverage that feature.
- Ensure approved plugin repositories/mirrors and no hard-coded credentials.
- Not treat `buildSrc` compiling successfully as sufficient proof that plugin conventions work in consumer projects.

### 15.1. Measure performance instead of guessing

A benchmark scenario:
1. Run a clean build (after cold Gradle caches if measuring cold builds).
2. Re-run the same tasks to measure up-to-date/cache reuse.
3. Edit a convention script in `buildSrc`; measure configuration time and task work.
4. Move the convention to an included build; run the same scenario with identical Gradle/JDK/dependencies.
5. Compare median times over multiple runs, number of scripts recompiled, tasks executed/`UP-TO-DATE`/`FROM-CACHE`, and configuration cache status.

Do not claim a migration is always faster by a fixed percentage. For small projects, the benefit of an included build may primarily be code ownership/classpath boundaries.

## 16. Troubleshooting `buildSrc`

| Symptom | Possible cause | How to fix |
| --- | --- | --- |
| `Unresolved reference: BuildText` in Gradle Kotlin script | Wrong class/package/import, file not under `buildSrc/src/main`, or `buildSrc` compile error. | Check paths, `./gradlew -p buildSrc build`, and compiler logs. |
| `Plugin [id: 'java-conventions'] was not found` | Wrong script plugin name/location/DSL plugin, or included build migration missing `pluginManagement.includeBuild`. | Check `src/main/kotlin/*.gradle.kts`, `kotlin-dsl`, and Settings. |
| `Could not resolve ...` in `buildSrc` | `buildSrc` missing repositories, network/credentials/mirror issues. | Check `buildSrc` Settings/build file; do not mistakenly edit root app repos. |
| `Unresolved reference: libs` in `buildSrc` | Root version catalog is not shared automatically. | Import catalog in `buildSrc` Settings or use explicit dependency notation. |
| `alias(libs.plugins...)` unusable in precompiled script | Plugin alias access limitation in plugin source sets. | Add plugin implementation dependency and apply ID without version. |
| Build scripts see helper, but `Main.java` cannot import it | `buildSrc` is build script classpath, not app `compileClasspath`. | Extract runtime logic into a library module with `implementation`. |
| Plugin configuration throws `NoSuchMethodError` | Plugin/Gradle API version/classloader dependency conflict. | Check `buildSrc` dependency versions and compatibility matrix. |
| Editing `buildSrc` causes many modules to reconfigure | Shared script classpath invalidation. | Measure CC/cache and consider smaller-scoped included build. |
| `:app:compileJava` cannot run due to `buildSrc` error | `buildSrc` compiles before project build scripts use it. | Fix `buildSrc` compiler/dependencies first. |
| Root `check` passes, but `buildSrc` tests haven't run | Main build only compiles build logic, does not run its separate test suite by default. | Have CI run `-p buildSrc check`. |
| Configuration Cache fails | Task action captures `Project`, nonserializable state, or undeclared inputs. | Read report, use `Property`/`Provider`/`ValueSource` APIs. |
| `No matching toolchains found` for `buildSrc` | JDK version for `buildSrc` not found/provisioned. | Check `javaToolchains` and JDK setup. |
| `buildSrc` plugin and `build-logic` plugin share the same ID | Two plugin sources causing potential resolution conflict. | Keep only one source per ID and check explicit inclusion. |
| Custom Java task compile error `DefaultTask` not found | Missing proper Gradle API compile classpath. | Use `java-gradle-plugin` or Gradle API dependency. |
| External plugin added in root, yet convention plugin cannot see it | `buildSrc` is an independent build, missing external plugin implementation. | Add the plugin implementation dependency to `buildSrc`. |
| App's Java runtime differs from Gradle Daemon JDK | Java toolchain and daemon JVM are separate contexts. | Check `./gradlew --version`, `javaToolchains`, `:app:run`. |

### 16.1. Useful diagnostic commands

```bash
./gradlew --version
./gradlew tasks --all

# Inspect buildSrc's own tasks and build.
./gradlew -p buildSrc tasks
./gradlew -p buildSrc build
./gradlew -p buildSrc dependencies --configuration runtimeClasspath

# Inspect main project.
./gradlew -q javaToolchains
./gradlew :app:run --info

# Test Configuration Cache twice.
./gradlew :app:run --configuration-cache
./gradlew :app:run --configuration-cache
```

`--info` is for debugging only; terminal logs depend on Gradle version, environment, cache state, and plugins. If `buildSrc` compilation fails, do not try to fix it by adding `implementation(...)` to the app when the error originates from the **`buildSrc` compile classpath**.

## 17. Best practices and decision criteria

- Place `buildSrc` directly at the **build root**. Do not turn it into an application source module.
- Keep `buildSrc` dependencies/repositories/version catalogs clear and separate; avoid leaking plugin dependencies.
- Use `kotlin-dsl`/`groovy-gradle-plugin` when authoring corresponding precompiled script plugins.
- Use purposeful convention plugins to reduce copy-paste and avoid global `subprojects` mutation.
- Split Java library/application/test conventions by contract; avoid one plugin applying too much.
- Put custom tasks in typed classes and use the `Property`/`Provider` API with declared inputs/outputs.
- Test helpers and convention plugins; a build logic quality gate is part of the release pipeline.
- Check Gradle Wrapper/JDK/plugin compatibility before every version upgrade.
- Observe configuration-cache misses and measure warm/cold builds instead of guessing.
- Choose included build `build-logic` when the repository is large or needs classpath isolation.
- Do not move helpers to an included build while overlooking direct import dependencies.
- Never embed secrets/tokens in `buildSrc` or logs.
- Do not force-migrate a small, rarely changing, working `buildSrc` without concrete benefit.

## 18. Self-check questions

1. **Does `buildSrc` need `include(":buildSrc")`?** — No, Gradle automatically detects the directory at the root.
2. **Does `buildSrc` `implementation("commons-lang3")` allow the app to compile with Commons Lang3?** — No, the application's classpath is a different scope.
3. **What is the plugin ID of `src/main/kotlin/java-conventions.gradle.kts`?** — `java-conventions`.
4. **Is root `libs.versions.toml` automatically passed into `buildSrc`?** — No, import/declare the catalog separately in `buildSrc` Settings.
5. **Why does a precompiled plugin's `plugins` block differ from the root's?** — External plugin implementations are needed on the build logic classpath; versions are usually declared via `buildSrc` dependencies.
6. **Can `buildSrc` be tested?** — Yes, run `./gradlew -p buildSrc test`/`check` once test tasks are configured.
7. **Does changing `buildSrc` necessarily make every `JavaCompile` task rerun?** — No, there are up-to-date/cache mechanisms; however, configuration/script classpath invalidation can be broad.
8. **When should you use a `build-logic` included build?** — When you need to separate plugins/classpaths and narrow the impact scope in large builds.
9. **When moving a directly imported helper class from `buildSrc` to an included build, is it still automatically visible?** — No; a plugin/extension or new classpath design is required.
10. **Must the Gradle Daemon JDK and the app's Java toolchain be the same version?** — Not necessarily; they serve different roles.

## 19. Quick reference table

| Item | Configuration/practice |
| --- | --- |
| `buildSrc` location | `<root>/buildSrc/` |
| Kotlin convention plugin source | `buildSrc/src/main/kotlin/name.gradle.kts` |
| Groovy convention plugin source | `buildSrc/src/main/groovy/name.gradle` |
| Kotlin build logic plugin | ``plugins { `kotlin-dsl` }`` (syntax inside Kotlin code fence). |
| Groovy build logic plugin | `plugins { id 'groovy-gradle-plugin' }` |
| Apply convention plugin | `plugins { id("java-conventions") }` |
| Java helper in `buildSrc` | `buildSrc/src/main/java/demo/build/BuildText.java` |
| Test `buildSrc` | `./gradlew -p buildSrc check` |
| View `buildSrc` dependencies | `./gradlew -p buildSrc dependencies --configuration runtimeClasspath` |
| Configure `buildSrc` repositories | `buildSrc/build.gradle(.kts)`/`buildSrc/settings.gradle(.kts)` |
| Share root version catalog | Import `../gradle/libs.versions.toml` in `buildSrc` Settings. |
| Explicit plugin build | `pluginManagement { includeBuild("build-logic") }` |
| Configuration Cache | `./gradlew --configuration-cache <task>` |
| Custom task state | `@Input Property<T>`, `@OutputFile`, `Provider` APIs. |
| Using helper in application runtime | Create a real library dependency instead of relying on `buildSrc` classpath. |
| Measure `buildSrc` impact | Compare configuration cache reuse, script recompilation, and task `UP-TO-DATE` before/after changes. |

**Conclusion:** `buildSrc` is a **special Gradle build compiled automatically to provide build logic to project scripts**. It helps centralize conventions and helpers, but also introduces **classpath coupling**: changing `buildSrc` dependencies/sources can invalidate many scripts and configuration caches. Clearly separate `buildSrc` dependencies from app runtime dependencies, manage repositories/catalogs independently, test build logic, and use typed Gradle APIs. For large builds, an **included build `build-logic`** is usually easier to maintain and can better bound invalidation; for small builds, `buildSrc` remains a simple, worthwhile choice.

### Official documentation

- [Gradle — Sharing Build Logic using buildSrc](https://docs.gradle.org/current/userguide/sharing_build_logic_between_subprojects.html): auto-detection, compilation, and script classpath.
- [Gradle — Structuring and Organizing Gradle Projects](https://docs.gradle.org/current/userguide/organizing_build_logic.html): `buildSrc` and reusable logic.
- [Gradle — Best Practices for Structuring Builds](https://docs.gradle.org/current/userguide/best_practices_structuring_builds.html): preferring included builds and invalidation analysis.
- [Gradle — Pre-compiled Script Plugins](https://docs.gradle.org/current/userguide/implementing_gradle_plugins_precompiled.html): Kotlin/Groovy plugin sources, plugin IDs, external dependencies.
- [Gradle — Convention Plugins](https://docs.gradle.org/current/userguide/implementing_gradle_plugins_convention.html): convention plugin patterns.
- [Gradle — Composite Builds](https://docs.gradle.org/current/userguide/composite_builds.html): explicit `includeBuild`/`pluginManagement`.
- [Gradle — Version Catalogs](https://docs.gradle.org/current/userguide/version_catalogs.html): importing catalogs into `buildSrc`.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): tracked inputs and cache invalidation.
- [Gradle — Configuration Cache Requirements](https://docs.gradle.org/current/userguide/configuration_cache_requirements.html): typed task state and Providers.
- [Gradle — Implementing Gradle Plugins](https://docs.gradle.org/current/userguide/implementing_gradle_plugins.html): binary/precompiled plugins and testing.