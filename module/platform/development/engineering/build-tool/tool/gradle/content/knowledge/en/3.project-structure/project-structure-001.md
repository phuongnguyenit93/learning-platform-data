# Initializing a Project with `gradle init` and Choosing the Right Template

## 1. Overview and Objectives

`gradle init` creates a new Gradle build skeleton from choices regarding the product type, language, DSL, testing framework, and project organization. After studying this lesson, you will be able to select the appropriate template instead of creating one at random, initialize a Java application or library yourself, understand the generated files, and verify the build using the Gradle Wrapper.

**Make this distinction from the start:** `init` is an operation that generates an initial structure. It does not implement your application's business logic, does not automatically turn a Java CLI into Spring Boot or Android, and does not replace dependency design, build pipelines, thorough testing, or production configuration reviews.

## 2. How Does `gradle init` Work?

Gradle provides the built-in `init` task through the **Build Init plugin** on the root project. In a new directory without a `build.gradle`, you can still run `gradle init` to generate a build. The plugin prompts for missing choices or accepts CLI arguments to automatically generate the skeleton.

```text
New project directory
       |
       v
   gradle init
       |
       +-- Choose type: application / library / plugin / basic / pom
       +-- Choose DSL: Groovy or Kotlin for build files
       +-- Choose test framework, name, package, Java version
       +-- Choose project structure (if supported by the template)
       |
       v
settings.gradle(.kts) + build.gradle(.kts)
gradlew + gradlew.bat + gradle/wrapper/*
sample source/test (for applicable build types)
       |
       v
./gradlew projects / build / test / run (depending on existing tasks)
```

Commonly generated files:

| Category | File/Directory | Role |
| --- | --- | --- |
| Settings | `settings.gradle` or `settings.gradle.kts` | Sets the root project name and declares which subprojects are included. |
| Build script | `build.gradle` or `build.gradle.kts` in the corresponding project | Applies plugins, declares repositories, dependencies, tasks, toolchain, and main class. |
| Wrapper | `gradlew`, `gradlew.bat`, `gradle/wrapper/gradle-wrapper.jar`, `gradle/wrapper/gradle-wrapper.properties` | Runs the Gradle version chosen by the project, even on machines without Gradle installed globally. |
| Source/test | `src/main/java`, `src/test/java`, or equivalent | Sample code and tests if supported by the template. |
| Version catalog | `gradle/libs.versions.toml` (if present) | Manages library or plugin aliases and versions. |

Templates and file layouts may vary by Gradle version. Do not assume all sources reside at the root: a new project may have a `:app` subproject with `app/build.gradle`.

## 3. Preparing Before Initialization

You need the **Gradle CLI** to run the `gradle init` command for the first time and a suitable JDK if building a Java project. Verify with:

```bash
gradle --version
java -version
javac -version
```

Two Java versions must be distinguished: the **JDK running Gradle itself** must be compatible with the Gradle version; whereas the **Java version used to compile the artifact** can be declared separately via a Java toolchain. For example, `--java-version 17` does not guarantee that JDK 17 is already installed or that a toolchain provisioning service is configured.

You should create the project in an empty directory, for example:

```bash
# macOS/Linux
mkdir hello-gradle
cd hello-gradle
gradle init
```

On Windows PowerShell, you can use `New-Item -ItemType Directory hello-gradle` and `Set-Location hello-gradle` before running `gradle init`. Alternatively, run it directly from the parent directory with the `--into` option to choose the output directory.

**Do not use `--overwrite` by default** when experimenting: this option allows overwriting existing files. With real source code, create a new directory or a copy to avoid modifying unreviewed files. When Gradle needs to download the distribution or dependencies, verify network connectivity, proxies, repositories, and access permissions.

## 4. Choosing the Appropriate Template

Decide based on the **output artifact** first, then select the DSL and test framework.

| Need | Build type | Why it fits |
| --- | --- | --- |
| Java application with `main()`, run from terminal | `java-application` | Uses the `application` plugin capabilities, providing a task to run the application after configuring the main class. |
| Java library/JAR for other modules to consume | `java-library` | Used for building libraries, testing, packaging, and dependency configurations such as `api`/`implementation`. |
| Writing a custom plugin to extend Gradle in Java | `java-gradle-plugin` | Skeleton for Gradle plugin authors, supporting testing of plugin logic. |
| Nearly empty Gradle skeleton | `basic` | Allows manually adding plugins/sources/tests as needed. |
| Kotlin/JVM application or library | `kotlin-application`, `kotlin-library` | Sources are Kotlin/JVM; build files can still use Kotlin or Groovy DSL. |
| Groovy or Scala application/library | `groovy-application`, `groovy-library`, `scala-application`, `scala-library` | Templates by source language. |
| Gradle plugin written in Kotlin or Groovy | `kotlin-gradle-plugin`, `groovy-gradle-plugin` | Corresponding plugin development skeletons. |
| Migrating an existing Maven build with `pom.xml` | `pom` | Converts Maven configuration to Gradle for further comparison and testing. |
| Native C++/Swift project | `cpp-application`, `cpp-library`, `swift-application`, `swift-library` | Templates for the native ecosystem and matching toolchains. |

**Template selection examples:** writing a Java CLI tool to read CSV → `java-application`; writing a validation JAR used by multiple services → `java-library`; writing a custom Gradle task/plugin for other repositories → `java-gradle-plugin`; wanting to design every configuration yourself → `basic`; having an existing multi-module Maven project to migrate → `pom` in a copy to verify equivalence.

Standard `gradle init` does not provide `spring-boot` or `android-application` types. For Spring Boot, select Gradle in Spring Initializr or apply the Spring Boot plugin/dependencies manually after creating a Java build. For Android, use Android Studio / the Android Gradle Plugin. Do not guess a build type solely from a framework name.

## 5. Key Choices in `gradle init`

### 5.1. Build Type: `--type`

`java-application` generates a runnable program skeleton with an entry point; `java-library` generates a skeleton for code consumed by other components. `java-gradle-plugin` creates a plugin used during the **Gradle build process**, which is different from applying the `java` plugin in a regular application. `basic` does not automatically configure Java compilation or testing. `pom` requires a valid Maven/POM project.

### 5.2. Configuration Language: `--dsl kotlin` or `--dsl groovy`

This is the language of the **build script**, not the application programming language. The following two snippets configure the `application` plugin equivalently:

```kotlin
// build.gradle.kts: Kotlin DSL
plugins {
    application
}

application {
    mainClass = "dev.example.app.App"
}
```

```groovy
// build.gradle: Groovy DSL
plugins {
    id 'application'
}

application {
    mainClass = 'dev.example.app.App'
}
```

Both can be used to build **Java sources**; the example assumes you already have a class `dev.example.app.App` containing `main`. Choose a DSL consistent with your project/team. Kotlin DSL enables IDE syntax and type checking; Groovy DSL commonly appears in many long-standing build scripts. Choosing `--dsl kotlin` does not automatically convert Java code into Kotlin.

### 5.3. Testing: `--test-framework`

For Java, `junit-jupiter` is the common choice for JUnit 5. Depending on the Gradle version and build type, options may include `junit` (JUnit 4), `testng`, and `spock`. Choose the framework matching your team's standard and verify with the `test` task after initialization. The template may generate a sample test class, but the existence of a test file does not guarantee that tests pass.

### 5.4. Name, Package, Directory: Three Distinct Concepts

| Flag | Example | Meaning |
| --- | --- | --- |
| `--project-name` | `hello-app` | Logical name of the root build, typically written to `settings.gradle(.kts)`. |
| `--package` | `dev.example.hello` | Java package of the sample sources, typically mapped to the `dev/example/hello` directory. |
| `--into` | `./hello-app` | Physical directory receiving the generated files; if omitted, the current directory is used. |

A hyphen `-` in `hello-app` is valid for a build name, but invalid in a Java package component. Packages should use lowercase letters separated by dots. Changing a package later requires updating `package`, `import`, and the corresponding source path.

### 5.5. Java Version: `--java-version`

For example, `--java-version 17` selects the Java version for the generated project. This is the target/toolchain choice for the source code; it differs from the JVM used to run Gradle. If the requested JDK is not available, the build may fail unless a toolchain resolver is properly configured.

### 5.6. Multi-Project Structure: `--split-project` and `--no-split-project`

Some templates support splitting functionality into multiple subprojects. When just starting to learn or for very small projects, start with `--no-split-project`. When you need to separate an application from a shared library, `--split-project` can serve as a starting point if supported by the template.

The flag name **does not guarantee** that sources always reside in the root build: a simple application may still have an `:app` subproject. Always inspect `settings.gradle(.kts)` and run `./gradlew projects` to determine the actual project paths.

### 5.7. Other Flags

- `--use-defaults`: uses default values for unspecified options, suitable for automation.
- `--comments`/`--no-comments`: enables or disables comments in generated files.
- `--incubating`/`--no-incubating`: allows or avoids incubating/experimental Gradle APIs and features.
- `--overwrite`: allows overwriting existing files; use only when intentionally accepted.
- `gradle help --task init`: looks up task options on the installed Gradle version.

The list of prompts, default values, and templates may change across versions. When unsure, consult the Build Init Plugin documentation for your Gradle version.

## 6. Approach A: Initializing with the Interactive Wizard

In a new directory, run:

```bash
gradle init
```

Gradle may prompt (in an order depending on the version) for: build type, source language, DSL, test framework, project name, Java package, Java version, and whether to split the project. Choose based on the **displayed option names**, rather than memorizing menu item numbers from an outdated tutorial.

Practice example: choose Java application, Groovy/Kotlin DSL as used by your team, JUnit Jupiter, package `dev.example.learning`, Java 17 if compatible, and a simple structure. Then run:

```bash
./gradlew --version
./gradlew projects
./gradlew build
```

When running `init` initially, the Gradle CLI is `gradle` because there is no Wrapper in the directory yet; after initialization, use `./gradlew` on macOS/Linux or `gradlew.bat` on Windows. There is no need to install the exact same Gradle version on every machine once a project has a valid Wrapper.

## 7. Approach B: Initializing a Java Application with Explicit Arguments

When you want repeatable results without interactive menus, pass the parameters explicitly. Example with Java 17, Groovy DSL, JUnit Jupiter, and a layout that does not split functionality:

```bash
# macOS/Linux: run in the parent directory
gradle init \
  --type java-application \
  --dsl groovy \
  --test-framework junit-jupiter \
  --package dev.example.hello \
  --project-name hello-app \
  --java-version 17 \
  --no-split-project \
  --use-defaults \
  --into ./hello-app

cd hello-app
./gradlew projects
./gradlew build
```

The trailing `\` is Bash/zsh line-continuation syntax. On Windows PowerShell, write the `gradle init` command on a single line:

```powershell
gradle init --type java-application --dsl groovy --test-framework junit-jupiter --package dev.example.hello --project-name hello-app --java-version 17 --no-split-project --use-defaults --into ./hello-app
Set-Location hello-app
.\gradlew.bat projects
.\gradlew.bat build
```

After generation, **do not assume** the app is always at the root or named `:app`: inspect the project list and each project's plugins before running tasks. If `./gradlew projects` shows that `:app` has the `application` plugin, use:

```bash
./gradlew :app:tasks --all
./gradlew :app:run
```

If the `application` plugin is at the root, the task is `./gradlew run`; if the project path is different, adjust accordingly.

### Java 17+ Post-Init Customization Example

Locate the source root of the project containing the `application` plugin, and add `dev/example/hello/HelloApp.java` inside that **project's** `src/main/java` directory:

```java
package dev.example.hello;

public final class HelloApp {
    private HelloApp() {
    }

    public static void main(String[] args) {
        System.out.println("Hello from Gradle!");
    }
}
```

Update the main class in the Groovy DSL build script of the application project:

```groovy
application {
    mainClass = 'dev.example.hello.HelloApp'
}
```

Run the `run` task on the right project. The program prints exactly:

```text
Hello from Gradle!
```

This is a **post-init customization** example; do not assume every Gradle version generates `HelloApp.java` or places sources at the root. The Java snippet is self-contained and compiles on JDK 17+ when placed under the matching package path.

## 8. Approach C: Initializing a Java Library

If you are building a library instead of a program with an entry point, choose `java-library`:

```bash
gradle init \
  --type java-library \
  --dsl kotlin \
  --test-framework junit-jupiter \
  --package dev.example.util \
  --project-name util-lib \
  --java-version 17 \
  --no-split-project \
  --use-defaults \
  --into ./util-lib

cd util-lib
./gradlew projects
./gradlew build
./gradlew test
```

This example creates **Java sources + Kotlin DSL**. The Java Library plugin typically provides compilation, testing, JAR packaging, and `build`; it does not automatically provide a `run` task like a Java application.

Example Java 17+ library class:

```java
package dev.example.util;

public final class TextUtil {
    private TextUtil() {
    }

    public static String greet(String name) {
        return "Hello, " + name;
    }
}
```

Place `TextUtil.java` in the proper source root/package path of the library project. Another application can use this class once it declares the dependency and puts the artifact on its classpath. The JAR produced by the `jar` task is typically located in `build/libs` of the library project. To test library code, write a JUnit test and run `test` instead of calling `run` on the library.

## 9. Approach D: `basic` for a Nearly Empty Skeleton

```bash
gradle init --type basic --dsl groovy --project-name sandbox --use-defaults --into ./sandbox
cd sandbox
./gradlew projects
./gradlew tasks
```

`basic` is a bare Gradle foundation; it does not mean the Java plugin, sources, or JUnit are configured. For instance, to enable Java compilation from an empty build, add to the relevant project's `build.gradle`:

```groovy
plugins {
    id 'java'
}
```

You will still need actual sources, repositories/dependencies, and tests. When the goal is clearly a Java application or library, a specialized template helps avoid repetitive setup steps.

## 10. When to Use the `pom` Template to Migrate from Maven?

Build Init can convert an existing Maven build with a `pom.xml` to Gradle. This is a migration task, not a way to create a new application from scratch. Use it only when you have a valid POM, perform it on a safe copy or branch, and then verify:

1. Dependencies, repositories, Maven scopes, exclusions, and transitive dependencies.
2. Maven plugins/goals versus Gradle plugins/tasks, and JAR/WAR packaging.
3. Sources/tests, Java version, profiles, generated sources, and resource filtering.
4. Build/test reports, output artifacts, and CI/publishing workflows.
5. Submodules, inter-module dependencies, and project-specific configurations.

`gradle init --type pom` can convert many common configurations, but it **does not prove** that the two builds are equivalent merely because `init` succeeded. For production builds, run comparative checks and fix any discrepancies.

## 11. Understanding the Generated Structure

A Java application build might look like the following, though actual paths depend on the template and Gradle version:

```text
hello-app/
├── settings.gradle                 # or settings.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/
│   ├── wrapper/
│   │   ├── gradle-wrapper.jar
│   │   └── gradle-wrapper.properties
│   └── libs.versions.toml          # if a version catalog is present
└── app/                             # if an :app project exists
    ├── build.gradle               # or build.gradle.kts
    └── src/
        ├── main/java/...
        └── test/java/...
```

`settings.gradle(.kts)` is the source of truth for the root name and project paths: `rootProject.name = 'hello-app'` sets the **name**, while `include 'app'` creates the **subproject path** `:app`. Do not infer the root build name into `:hello-app:run`.

Whichever project owns a `build.gradle(.kts)`, that file configures its plugins, tasks, and dependencies. For `application`, verify `mainClass`; for `java-library`, check the appropriate dependency configurations.

`gradle/wrapper/gradle-wrapper.properties` declares the Gradle distribution/version. `gradlew`, `gradlew.bat`, and `gradle-wrapper.jar` form the consistent runner across developer machines and CI. **Commit all four Wrapper files** along with the source code; by convention, do not commit `build/` (build output).

`gradle/libs.versions.toml`, if present, provides aliases for dependencies/plugins; alias names used in build scripts must match the catalog. You do not need to create a catalog manually unless your current project requires it.

## 12. Wrapper and Post-Init Verification Commands

| Action | macOS/Linux | Windows |
| --- | --- | --- |
| Check active Gradle/JVM | `./gradlew --version` | `gradlew.bat --version` |
| List projects | `./gradlew projects` | `gradlew.bat projects` |
| List tasks | `./gradlew tasks --all` | `gradlew.bat tasks --all` |
| Run full build lifecycle | `./gradlew build` | `gradlew.bat build` |
| Run tests if task exists | `./gradlew test` | `gradlew.bat test` |
| Run app in `:app` project if present | `./gradlew :app:run` | `gradlew.bat :app:run` |

Verify step by step:

- `--version` proves the Wrapper launches and shows the actual Gradle/JVM in use. On the first run, downloading the Gradle distribution over the network can be a source of failure.
- `projects` shows the project paths for targeting tasks accurately.
- `tasks --all` helps determine which projects actually have `application`, `test`, or `jar` tasks.
- `build` executes the build lifecycle defined by plugins; for Java projects, this typically includes compile, test, and assemble.
- `test` can only be invoked when a `test` task exists; in `basic` without a Java plugin, having no `test` task is normal.
- `run` belongs to a project with application capabilities; do not call `:app:run` unless you see an `:app` project.
- For a library, check the JAR generated by the `jar` task under that project's `build/libs`.

**Do not use a fixed task count or template stdout as acceptance criteria.** Source classes, dependency versions, file names, and logs vary by Gradle version, `split-project` choice, and cache state. The criteria are that the expected tasks exist, the build succeeds, and the artifact matches the goal.

When errors occur, use `./gradlew build --stacktrace` to inspect the root cause; use `./gradlew help --task build` to view task details. Check Java–Gradle compatibility before assuming a JDK error is a template bug.

## 13. Single-Project vs. Multi-Project After Init

For a first lesson, keeping the structure compact is a good choice. When a product grows to include an application and a library that should be built and tested independently, you can design `:app` and `:core` projects. This is a **post-init self-organization** example; it does not mean `gradle init` always creates these exact names:

```groovy
// settings.gradle
rootProject.name = 'sample-multi'
include 'app', 'core'
```

```groovy
// core/build.gradle
plugins {
    id 'java-library'
}
```

```groovy
// app/build.gradle
plugins {
    id 'application'
}

dependencies {
    implementation project(':core')
}
```

The `:app` application needs the `:core` library's artifact on its classpath. Gradle determines the required producer tasks from dependency metadata; there is no need to mechanically add `dependsOn(':core:build')` in place of a project dependency. If you choose `--split-project`, inspect the generated sources and settings to understand the actual subprojects; this option does not make long-term architectural decisions for you.

## 14. Common Errors and Troubleshooting

| Symptom or Misconception | Correct Understanding and Action |
| --- | --- |
| `gradle` not recognized | Install the Gradle CLI / check `PATH` to initialize the project the first time; afterward use the Wrapper. |
| Gradle reports incompatible Java | Check `java -version`, `gradle --version`, and the Gradle–JDK compatibility matrix. |
| Chose `--dsl kotlin` expecting Kotlin source code | DSL only controls build scripts; choose `kotlin-application` if you need Kotlin source code. |
| `Task 'run' not found` | `java-library`/`basic` do not provide `run` by default; inspect plugins and `tasks --all`. |
| `Project 'app' not found` | Do not assume `:app` always exists; inspect `settings.gradle(.kts)` and `projects`. |
| `--type spring-boot` or `--type android-application` fails | Not default built-in template types; use dedicated generators/plugins. |
| Package like `my-app` is invalid | Java packages use forms like `dev.example.app`, unlike build names. |
| `gradle init` refuses or attempts to overwrite existing files | Initialize in an empty directory or a copy; avoid `--overwrite`. |
| Wrapper fails to download | Check the Gradle distribution URL, network, certificates, proxy, firewall, and cache. |
| Test or dependency resolution errors | Check the test framework, repositories, dependencies, JDK, and stacktrace. |
| Converted Maven project produces different artifacts | Compare scopes, plugins, packaging, lifecycle, and tests, and continue migrating. |
| Tutorial source paths do not match generated files | Structure varies by version/layout; read the actual output of `init`. |

### Quick Verification Checklist

- [ ] Build type matches the deliverable: application/library/plugin/basic/pom.
- [ ] Source language, DSL, test framework, and Java version are deliberately chosen.
- [ ] `--project-name`, `--package`, and `--into` are properly distinguished; package is valid.
- [ ] Existing sources were not unintentionally overwritten.
- [ ] `settings.gradle(.kts)`, build scripts, and project paths have been inspected.
- [ ] Wrapper is complete, used to run builds, and committed to Git.
- [ ] `./gradlew --version` and `./gradlew projects` work.
- [ ] `./gradlew build` succeeds; `test`/`run` work on the right project when tasks exist.
- [ ] Sample sources/tests, plugins, dependencies, artifacts, and Java toolchain have been reviewed.

## 15. Quick Reference Rules

```text
Java application needing main()/run?    → java-application
Java API/JAR for other code to call?     → java-library
Writing a plugin for Gradle?             → java-gradle-plugin
Need an empty skeleton to configure?     → basic
Existing Maven pom.xml to migrate?       → pom (and verify with tests)
Need Kotlin/Groovy/Scala/native sources? → choose the language-specific type
```

After choosing the **product type**, decide in order: **DSL → test framework → Java version → name/package → project layout → target directory**. Use `gradle init` to **create** the build and `./gradlew` or `gradlew.bat` to **execute** the build.

**Official sources to check when updating Gradle:**

- [Build Init Plugin](https://docs.gradle.org/current/userguide/build_init_plugin.html) — build types and CLI flags.
- [Installing Gradle](https://docs.gradle.org/current/userguide/installation.html) — installation and setup.
- [Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html) — components, usage, and updating the Wrapper.
- [Structuring and Organizing Gradle Projects](https://docs.gradle.org/current/userguide/organizing_gradle_projects.html) — root/subprojects and layout.
- [Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html) — Gradle–Java compatibility.
