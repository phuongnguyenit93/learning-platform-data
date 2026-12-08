# Kotlin Syntax Needed for .gradle.kts Build Scripts

## 1. Lesson Objectives

**Gradle Kotlin DSL** lets you write Gradle configuration using Kotlin syntax in files such as `build.gradle.kts` and `settings.gradle.kts`. To use it effectively, you do not need to learn the entire Kotlin language up front; however, you do need to understand the Kotlin constructs that commonly appear in scripts and how they interact with the Gradle API.

After this lesson, you can:

- Read the `plugins { }`, `repositories { }`, `dependencies { }`, `java { }`, and `tasks { }` syntax in `build.gradle.kts`.
- Use functions, strings, `val`/`var` variables, lambdas, generic types, and receivers in a build script.
- Distinguish regular Kotlin assignment from configuring Gradle's `Property<T>` and `Provider<T>`.
- Register tasks with `tasks.register(...)`, configure existing tasks with `tasks.named(...)`, and declare `dependsOn(...)`.
- Translate common Groovy DSL patterns into Kotlin DSL without copying the syntax verbatim.
- Create, run, and self-verify a Java 17 application with a complete `build.gradle.kts` configuration.

**Scope limitation:** This lesson focuses on Kotlin used for *build descriptions*. It does not require writing applications in Kotlin, does not dive into advanced syntax such as coroutines or metaprogramming, and does not treat a Gradle script like a regular Kotlin `main()` program.

## 2. What Is Kotlin DSL? Where Does It Run?

Gradle supports two common DSLs:

| Role | Groovy DSL | Kotlin DSL |
| --- | --- | --- |
| Configure a single project | `build.gradle` | `build.gradle.kts` |
| Configure build structure | `settings.gradle` | `settings.gradle.kts` |
| Optional initialization script | `init.gradle` | `init.gradle.kts` |
| Syntax language | Groovy | Kotlin |
| Core Gradle API | Same Gradle API | Same Gradle API |

The `.kts` extension stands for **Kotlin script**. Gradle compiles and evaluates the script according to the build lifecycle; objects such as `Project`, `Settings`, `Task`, `Provider`, and `Configuration` come from Gradle and its plugins.

Example of a short `build.gradle.kts` file:

~~~kotlin
plugins {
    id("java")
}

group = "com.example"
version = "1.0.0"

repositories {
    mavenCentral()
}
~~~

The lines above **do not compile a Kotlin application source file**. They declare the project, apply the Java plugin, and configure the repository. You can fully use `build.gradle.kts` to build **Java source code** in `src/main/java` without any `.kt` files.

Conversely, when you want to **compile Kotlin source code**, you need an appropriate plugin, such as the Kotlin JVM plugin; simply renaming `build.gradle` to `build.gradle.kts` does not automatically add the ability to compile Kotlin sources.

Files within the same multi-project build can use different DSLs, though teams usually choose one consistent style to reduce maintenance effort.

## 3. Minimal Kotlin Knowledge: Values, Variables, Types

### 3.1. `val`, `var`, and `=` Assignment

In Kotlin:

- `val`: a reference assigned only once; prefer this for values that do not need reassignment.
- `var`: a variable that can be reassigned.
- `=`: regular assignment; in Gradle DSL extensions, it is also commonly Kotlin property assignment syntax when supported by the API.

Illustrative Kotlin code example (can be placed in a script processing block):

~~~kotlin
val moduleName = "catalog"
val javaVersion: Int = 17

var buildMode = "debug"
buildMode = "release"

println("$moduleName, Java $javaVersion, mode=$buildMode")
~~~

Printed line:

~~~text
catalog, Java 17, mode=release
~~~

Kotlin usually infers the type automatically: `val moduleName = "catalog"` is a `String`, and `val javaVersion = 17` is an `Int`. When needed, declare the type explicitly using `:` such as `val javaVersion: Int = 17`.

**Do not confuse `val` with deep object immutability:** `val items = mutableListOf("app")` prevents reassigning the `items` variable to another list, but you can still call `items.add("lib")` because the object itself is mutable. In build scripts, prefer configuring via Gradle APIs rather than arbitrarily mutating internally used collections.

### 3.2. Names, Semicolons, Comments

Kotlin uses parentheses `()` when calling functions with arguments:

~~~kotlin
println("Build started")
val names = listOf("app", "library")
val count = names.size
~~~

Trailing semicolons at the end of lines are usually **not needed**. Comments:

~~~kotlin
// Single-line comment.

/*
Multi-line
comment.
*/
~~~

Regular names use letters, digits, and underscores; they are case-sensitive. Kotlin also allows *backtick identifiers* to use names that are invalid as normal identifiers, for example `val ` (some built-in plugin DSLs use backtick-enclosed names); for new scripts, use simple and meaningful names.

### 3.3. Strings: Double Quotes Are Required for String

~~~kotlin
val pluginId = "java"
val version = "1.0.0"
val firstLetter: Char = 'j'
~~~

In Kotlin, `"java"` is a `String`; `'j'` is a `Char`. Writing `'java'` is invalid because a char literal contains multiple characters. This is a very common error when copying Groovy configuration into Kotlin DSL:

~~~groovy
// Groovy DSL
plugins { id 'java' }
dependencies { implementation 'org.example:tool:1.0' }
~~~

~~~kotlin
// Kotlin DSL
plugins { id("java") }
dependencies { implementation("org.example:tool:1.0") }
~~~

The `implementation(...)` line is only valid when a plugin has created that configuration (for example, the Java plugin) and an appropriate repository/dependency exists; this is a **syntax** illustration, not a standalone project example with the `org.example:tool:1.0` coordinates.

### 3.4. String Templates: `$name` and `${expression}`

Kotlin lets you interpolate information into strings:

~~~kotlin
val name = "api"
val count = 3

println("Project: $name")
println("Uppercase: ${name.uppercase()}")
println("Count next: ${count + 1}")
~~~

Stdout:

~~~text
Project: api
Uppercase: API
Count next: 4
~~~

When interpolating only a simple variable name, use `$name`. When an expression is needed, use `${...}`. Do not confuse this with `$` syntax in shell scripts or environment variables.

Kotlin has triple-quoted raw strings:

~~~kotlin
val message = """
    First line
    Second line
""".trimIndent()

println(message)
~~~

Stdout:

~~~text
First line
Second line
~~~

Raw strings are useful when configuring multi-line text, yet they still support string interpolation. To produce a literal dollar character in a regular string, use `\$`. Do not arbitrarily use raw strings for filesystem paths when Gradle APIs already provide `file(...)` and `layout.projectDirectory`.

## 4. Calling Functions, Named Arguments, and Generic Types

### 4.1. Functions and Arguments

Kotlin calls functions using parentheses:

~~~kotlin
println("Hello")
val files = files("README.md", "LICENSE")
val projectPath = project(":library")
~~~

In `build.gradle.kts`, `files(...)` and `project(...)` are Gradle APIs available in the project script context; they are not standalone Kotlin functions usable in any application.

When an API provides named parameters, Kotlin can use **named arguments**:

~~~kotlin
apply(plugin = "java")
~~~

This is valid syntax for applying a plugin in a project script, but in a new build script you should prefer `plugins { id("java") }` because Gradle can generate **type-safe accessors** for model elements contributed by the plugin.

### 4.2. Custom Functions in a Build Script

~~~kotlin
fun artifactName(module: String, version: String): String {
    return "$module-$version.jar"
}

println(artifactName("app", "1.0"))
~~~

Stdout:

~~~text
app-1.0.jar
~~~

`fun` declares a function; `module: String` specifies the parameter type, and `: String` after `)` is the return type. You can use the shorter expression-body form:

~~~kotlin
fun artifactName(module: String, version: String) =
    "$module-$version.jar"
~~~

In small build scripts, helper functions can help avoid repetition. For larger build logic, move it into a separately managed plugin/convention plugin; do not let the root `build.gradle.kts` turn into a long, hard-to-test utility library.

### 4.3. Generic Types in the Gradle API

Kotlin uses `<T>` to represent generic types:

~~~kotlin
val modules: List<String> = listOf("app", "library")
val count: Int = modules.size
~~~

When working with tasks, you will encounter:

~~~kotlin
tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
}
~~~

`JavaCompile` is a Gradle task type. `withType<JavaCompile>()` filters tasks of that exact type; `configureEach` lazily configures matching tasks when they need to be realized. The build script must know the `JavaCompile` type (you can explicitly import `org.gradle.api.tasks.compile.JavaCompile`); and the project needs to apply a plugin that creates compile tasks if you want actual tasks to configure.

Similarly, `tasks.named<Test>("test") { ... }` requires a task named `test` of type `Test`. If a task does not exist yet, `named` does not create it automatically; a plugin or task registration step is required first.

## 5. Lambdas, Trailing Lambdas, and Receivers: The Key to Reading Gradle DSL

Most Kotlin DSL blocks are **function calls with lambdas**. For example:

~~~kotlin
repositories {
    mavenCentral()
}
~~~

This is a shorthand way of passing a lambda to a repository configuration API. The lambda is placed after the function call when it is the final parameter (*trailing lambda*). Inside the lambda, the receiver is the object Gradle wants you to configure; therefore, you can write `mavenCentral()` or `group = "learning"` without always spelling out the receiver name.

Example:

~~~kotlin
tasks.register("greet") {
    group = "learning"
    description = "Print a message"

    doLast {
        println("Hello from task")
    }
}
~~~

Breaking down the meaning:

1. `tasks.register("greet")` registers a task and takes a configuration lambda.
2. Inside the configuration lambda, `group` and `description` belong to the task being configured.
3. `doLast { ... }` adds a **task action**.
4. The `println("Hello from task")` line inside `doLast` only runs when the task is actually executed.

### 5.1. Lambdas with Explicit Parameters

With Kotlin lists, you often use:

~~~kotlin
val modules = listOf("api", "web")
modules.forEach { module ->
    println("Module: $module")
}
~~~

Stdout:

~~~text
Module: api
Module: web
~~~

`module ->` declares the lambda parameter. With a single parameter, Kotlin provides the implicit `it` variable:

~~~kotlin
listOf("api", "web").forEach {
    println(it)
}
~~~

**Important distinction to remember:** `forEach { module -> ... }` has a *lambda parameter*. Many Gradle blocks such as `tasks.register { ... }` are *lambdas with a receiver*, allowing direct access to properties of the object being configured. You cannot arbitrarily replace every block with `it` as if they were the same kind.

### 5.2. Nested Contexts

~~~kotlin
tasks.register("sample") {
    group = "learning"

    doLast {
        println("Task action executed")
    }
}
~~~

In the outer block, `group` is a property of the task. Inside the `doLast` block, the action runs at execution time. In `java { toolchain { ... } }`, the receiver at each level differs: the Java extension, then the Java toolchain spec.

When encountering an `Unresolved reference` error, check which receiver you are inside and whether the plugin provides that API. This is usually a **DSL context** issue, not a "Kotlin does not support Gradle" error.

## 6. Essential Kotlin DSL Patterns for Five Main Configuration Categories

### 6.1. `plugins { }`

~~~kotlin
plugins {
    id("java")
    id("application")
}
~~~

`id("java")` applies the Java plugin, and `id("application")` applies the Application plugin, where the Application plugin already applies the necessary Java capabilities. Writing both in this example is valid, though normally `id("application")` alone is enough.

For external plugins, the syntax is typically:

~~~kotlin
plugins {
    id("some.external.plugin") version "1.2.3"
}
~~~

This is a **plugin DSL syntax illustration**: the plugin ID `some.external.plugin` is not verified as an existing plugin. In a real project, replace it with an actual ID/version and configure an appropriate plugin repository. Do not put this dummy example into a runnable build.

Do not place arbitrary code lines before the `plugins` block of a build script. This block has special syntax and ordering rules so Gradle can handle plugin resolution and generate accessors.

### 6.2. `repositories { }`

~~~kotlin
repositories {
    mavenCentral()
}
~~~

This is where you declare repositories used to resolve **project dependencies**. Configuring repositories for finding **plugins** can be placed in `pluginManagement { repositories { ... } }` inside `settings.gradle.kts`; the two scopes are distinct.

Settings example:

~~~kotlin
pluginManagement {
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}

rootProject.name = "sample"
~~~

In a project that does not use external plugins, you may not need to write `pluginManagement` yourself. Only add the repositories actually required, according to your project's trusted source policy.

### 6.3. `dependencies { }`

~~~kotlin
dependencies {
    implementation("org.apache.commons:commons-lang3:3.14.0")
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
}
~~~

This configures dependencies **once the Java plugin or a plugin creating those two corresponding configurations has been applied**. Coordinates in the form `group:artifact:version` are Kotlin strings passed to a Gradle function. There are no single quotes, and parentheses are not omitted.

A real project needs `repositories { mavenCentral() }` (or an appropriate repository) to download external dependencies. `testImplementation` adds the library to the test classpath; declaring JUnit Jupiter alone does not guarantee the test task is configured to run on JUnit Platform. Section 10 presents a more complete test configuration example.

**Project dependency** in a multi-project build:

~~~kotlin
dependencies {
    implementation(project(":library"))
}
~~~

`project(":library")` is a Gradle call that resolves a project path; the `:` is not a filesystem separator. There must be an `include(":library")` in that build's settings.

### 6.4. `java { toolchain { } }`

~~~kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}
~~~

`languageVersion` is a `Property<JavaLanguageVersion>`, so you call `set(...)` with an appropriately typed value. This differs from `val javaVersion = 17`: one configures a property with Gradle's managed value mechanism, while the other is just a Kotlin variable.

A toolchain specifies the matching JDK required to execute Java tasks. If the machine does not yet have JDK 17 and no auto-provisioning mechanism is configured, Gradle may report that no matching toolchain was found. **Java toolchains do not replace the need to use a sufficiently recent JDK to launch Gradle itself.**

### 6.5. `tasks { }` and Task Actions

~~~kotlin
tasks.register("hello") {
    group = "learning"
    description = "Kotlin DSL illustration"

    doLast {
        println("Hello, Gradle Kotlin DSL!")
    }
}
~~~

Running `gradle --quiet hello` from the root prints:

~~~text
Hello, Gradle Kotlin DSL!
~~~

`group` helps categorize the task when listed with `gradle tasks`; `description` helps users understand its purpose. The new task is registered during configuration, while `doLast` is executed when the task needs to run.

## 7. Distinguishing Kotlin Property Assignment from Gradle Property/Provider

This is the most important boundary after understanding lambdas.

### 7.1. Direct Assignment to a Regular Property

~~~kotlin
group = "com.example"
version = "1.0.0"

tasks.register("sample") {
    group = "learning"
    description = "Sample task"
}
~~~

These regular `String`-typed properties can be assigned with `=` in their corresponding DSL context.

### 7.2. `Property<T>` and `set(...)`

Many modern Gradle configurations use `Property<T>`, `ListProperty<T>`, `DirectoryProperty`, `RegularFileProperty`, etc.:

~~~kotlin
application {
    mainClass.set("example.Main")
}

tasks.named<Jar>("jar") {
    archiveFileName.set("example.jar")
    destinationDirectory.set(layout.buildDirectory.dir("packages"))
}
~~~

The example requires the `application`/`java` plugins so the relevant extensions and tasks exist. These `set(...)` calls configure Gradle-managed objects, which can accept a value or an appropriate `Provider`.

Some Gradle/Kotlin DSL versions support lazy assignment syntax `property = value` for Gradle managed properties. However, **`set(...)` is the clearest and most recognizable way** when learning `Property<T>` and when referencing the API. Do not assume that every property is a regular Kotlin `var`.

### 7.3. `Provider<T>`: Holding a Lazily Computed Value

~~~kotlin
val audience = providers.gradleProperty("audience").orElse("team")

tasks.register("greetAudience") {
    doLast {
        println("Hello, ${audience.get()}!")
    }
}
~~~

Run:

~~~bash
gradle --quiet greetAudience
gradle --quiet greetAudience -Paudience=Java
~~~

Respectively, the task stdout is:

~~~text
Hello, team!
~~~

and:

~~~text
Hello, Java!
~~~

Explanation:

- `providers.gradleProperty("audience")` creates a provider that reads the Gradle property named `audience`.
- `orElse("team")` provides a default value when the property is absent.
- `get()` reads the provider's value when the action needs it.
- `-Paudience=Java` passes a project property from the CLI. It is **not synonymous** with an OS environment variable.

A `Provider<T>` typically allows Gradle to track dependencies between values and support lazy configuration. Avoid calling `get()` eagerly at the top level just to print debug output, as this can force value evaluation earlier than necessary.

### 7.4. Layout API and File Handling

~~~kotlin
val reportFile = layout.buildDirectory.file("reports/summary.txt")

tasks.register("writeSummary") {
    outputs.file(reportFile)

    doLast {
        val destination = reportFile.get().asFile
        destination.parentFile.mkdirs()
        destination.writeText("Build summary", Charsets.UTF_8)
    }
}
~~~

This snippet is a **Gradle task** that can be added to `build.gradle.kts`. Run:

~~~bash
gradle writeSummary
~~~

It creates the file `build/reports/summary.txt` containing exactly:

~~~text
Build summary
~~~

Important difference: `layout.buildDirectory.file(...)` creates a path provider, `outputs.file(...)` declares the output to Gradle, and the file-writing operation is placed inside `doLast`. Because the content is fixed and the output is declared, the task can be marked up-to-date on subsequent runs if inputs/outputs have not changed. For real tasks, declare your changing inputs rather than relying solely on outputs.

**Do not** place `file("build/reports/summary.txt").writeText(...)` directly at the top level of the build script. Otherwise, the file gets written during configuration, even when you only want to list tasks.

## 8. Registering, Configuring, and Connecting Task Relationships in Kotlin

### 8.1. `register` to Create a Task; `named` to Configure an Existing Task

~~~kotlin
val prepare = tasks.register("prepare") {
    doLast {
        println("Prepare")
    }
}

tasks.register("deliver") {
    dependsOn(prepare)

    doLast {
        println("Deliver")
    }
}
~~~

Running `gradle --quiet deliver`:

~~~text
Prepare
Deliver
~~~

`prepare` is a `TaskProvider<Task>` returned by `tasks.register`. `dependsOn(prepare)` uses the provider directly; `prepare.get()` is not needed. Calling `get()` can cause the task to be realized unnecessarily early.

To configure an existing task:

~~~kotlin
tasks.named("deliver") {
    description = "Run prepare then deliver"
}
~~~

`named(...)` looks up an already-registered task; it does not create a new task. With an explicitly typed task:

~~~kotlin
tasks.named<Test>("test") {
    useJUnitPlatform()
}
~~~

This is an **additional snippet** that only works when a plugin has already created the `test` task. It requires the `Test` type from `org.gradle.api.tasks.testing.Test`, provided by Gradle via the corresponding API/import.

### 8.2. Creating a Task with a Built-in Type

~~~kotlin
tasks.register<Copy>("copyGuides") {
    from(layout.projectDirectory.dir("guides"))
    into(layout.buildDirectory.dir("collected-guides"))
}
~~~

`Copy` is a Gradle task type. The task copies files from the `guides` directory in the project into a directory inside `build`. This is an illustrative snippet; if `guides` does not exist or has no files, the task may have no source to copy. In cases where input files are actually outputs of another task, pass the properly wired Provider instead of trying to guess execution order with commands.

### 8.3. Configuring All Tasks of a Type Lazily

~~~kotlin
tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
}
~~~

This configuration applies to Java compile tasks that currently exist or are registered later, when they are configured. Import `JavaCompile` if the IDE/Gradle does not provide it via implicit imports:

~~~kotlin
import org.gradle.api.tasks.compile.JavaCompile
~~~

The `<JavaCompile>` syntax is a Kotlin generic. It selects a **task type**, not an XML expression or HTML tag.

### 8.4. `dependsOn` vs. `mustRunAfter`

~~~kotlin
val checkInputs = tasks.register("checkInputs") {
    doLast { println("Check inputs") }
}

tasks.register("releaseBundle") {
    dependsOn(checkInputs)
    doLast { println("Release bundle") }
}
~~~

`dependsOn` requires the dependency task. If you only write `mustRunAfter(checkInputs)`, Gradle guarantees the ordering **if both tasks are selected**, but does not pull `checkInputs` into the task graph automatically.

If a task generates files for another task, you usually need a dependency relationship or input/output wiring from which Gradle can infer the dependency; using `mustRunAfter` merely to patch a build with undeclared file dependencies is error-prone.

## 9. Complete Java 17 Example Using .gradle.kts

This section presents a **runnable** project; it demonstrates how Kotlin DSL configures a simple Java application. The application code is Java, while the build files are Kotlin DSL.

### 9.1. Directory Structure

~~~text
kotlin-dsl-lab/
├── settings.gradle.kts
├── build.gradle.kts
└── src/
    └── main/
        └── java/
            └── demo/
                └── Main.java
~~~

Requirements:

- A compatible Gradle version and JDK 17 (you can use a prepared Gradle Wrapper).
- No external dependencies need to be downloaded to run basic Java code because it only uses the Java Standard Library and built-in Gradle plugins.
- Directory structure matches the package/class in the files below exactly.

### 9.2. settings.gradle.kts

~~~kotlin
rootProject.name = "kotlin-dsl-lab"
~~~

This is a Kotlin script whose receiver is Gradle's `Settings`, not a configuration for a Java class.

### 9.3. build.gradle.kts

~~~kotlin
import org.gradle.api.tasks.compile.JavaCompile

plugins {
    id("application")
}

group = "demo"
version = "1.0.0"

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

application {
    mainClass.set("demo.Main")
}

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
}

tasks.register("helloDsl") {
    group = "learning"
    description = "Verify custom Kotlin DSL task"

    doLast {
        println("Hello from Kotlin DSL task")
    }
}
~~~

Block-by-block explanation:

1. `import ...JavaCompile` brings the task type into scope.
2. `plugins { id("application") }` applies the plugin that creates tasks like `run` and provides Java support.
3. `group` and `version` define project/artifact metadata; they are not external Maven dependency coordinates.
4. `repositories { mavenCentral() }` declares where to fetch dependencies when the project uses external libraries; this pure Java example does not need network dependencies.
5. `java { toolchain { ... } }` requests JDK 17 for Java tasks.
6. `application { mainClass.set("demo.Main") }` specifies the entrypoint. This is the **fully qualified** class name, including package.
7. `tasks.withType<JavaCompile>().configureEach` sets the encoding for Java compile tasks.
8. `tasks.register("helloDsl")` declares a task with an action that prints a line of text.

### 9.4. Java Code

File `src/main/java/demo/Main.java`:

~~~java
package demo;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println("Hello from Java 17 application");
    }
}
~~~

The package name `demo` and class `Main` combine to form `demo.Main`, matching the `mainClass` configuration. This is a valid standalone Java file under Java 17.

### 9.5. Running and Checking Stdout

From inside the `kotlin-dsl-lab` directory:

~~~bash
gradle --quiet helloDsl
gradle --quiet run
gradle --console=plain build
~~~

Output of the **first command**:

~~~text
Hello from Kotlin DSL task
~~~

Output of the **second command**:

~~~text
Hello from Java 17 application
~~~

The `gradle build` command executes the corresponding build tasks and generates output in `build/`; exact logs depend on the Gradle version, cache state, and environment, so there is no single fixed stdout.

If you do not have a Gradle Wrapper yet, once a compatible Gradle version is installed you can run `gradle wrapper` at the root to generate the wrapper files and commit them with the project. Then use:

~~~bash
# macOS / Linux
./gradlew --quiet helloDsl
./gradlew --quiet run
./gradlew build

# Windows (PowerShell or Command Prompt)
gradlew.bat --quiet helloDsl
gradlew.bat --quiet run
gradlew.bat build
~~~

The Wrapper ensures everyone runs the same Gradle version as configured by the project. If JDK 17 is not installed or toolchain provisioning is not available, `run`/`build` may fail when Gradle looks for a compiler; that is a toolchain issue, not Kotlin DSL lacking a Java compiler.

### 9.6. Optionally Verifying the Java File Independently Without Gradle

From the `kotlin-dsl-lab` directory, with JDK 17:

~~~bash
javac -d out src/main/java/demo/Main.java
java -cp out demo.Main
~~~

Exact stdout:

~~~text
Hello from Java 17 application
~~~

These two commands verify the validity of the Java code; they **do not check the syntax of build.gradle.kts**. To verify Kotlin DSL, you must still invoke a Gradle task such as `gradle help`, `gradle helloDsl`, or `gradle build`.

## 10. Kotlin DSL When Declaring Java Tests

When a project needs JUnit 5, configure the dependencies and the test task. The following snippet is **added** to `build.gradle.kts` in a project that has already applied the `application` or `java` plugin:

~~~kotlin
dependencies {
    testImplementation(platform("org.junit:junit-bom:5.11.4"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.named<Test>("test") {
    useJUnitPlatform()
}
~~~

Explanation:

- `testImplementation(platform(...))` uses the JUnit BOM to manage versions of JUnit components.
- `testImplementation("org.junit.jupiter:junit-jupiter")` provides the JUnit Jupiter API/engine according to the BOM.
- `testRuntimeOnly("org.junit.platform:junit-platform-launcher")` adds the platform launcher to the test runtime (useful with recent Gradle versions).
- `useJUnitPlatform()` configures the `test` task to run using JUnit Platform.

This snippet requires `repositories { mavenCentral() }` or an equivalent repository and access to dependency artifacts. It **does not automatically create test cases**; to actually have tests, you need code in `src/test/java`. Example file `src/test/java/demo/MainTest.java`:

~~~java
package demo;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

final class MainTest {
    @Test
    void additionWorks() {
        assertEquals(4, 2 + 2);
    }
}
~~~

Run:

~~~bash
gradle --console=plain test
~~~

When tests pass, Gradle finishes successfully and may generate reports in `build/reports/tests/test/`. No fixed test stdout is shown because JUnit/Gradle typically does not print a line of text for each assertion and logs vary by version.

**Syntax note:** Kotlin DSL does not change how you write `@Test`, `assertEquals`, or Java packages. It only configures how Gradle compiles and runs that test suite.

## 11. Kotlin DSL in Multi-Project Builds

Assume the structure:

~~~text
workshop/
├── settings.gradle.kts
├── build.gradle.kts
├── app/
│   └── build.gradle.kts
└── library/
    └── build.gradle.kts
~~~

`settings.gradle.kts`:

~~~kotlin
rootProject.name = "workshop"
include(":app", ":library")
~~~

`library/build.gradle.kts`:

~~~kotlin
plugins {
    id("java-library")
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
    id("application")
}

dependencies {
    implementation(project(":library"))
}

application {
    mainClass.set("example.app.Main")
}
~~~

These snippets illustrate valid Kotlin DSL syntax for structure and project dependencies; **they are not yet a complete runnable program**, because the example does not yet provide the Java files corresponding to `example.app.Main` and library classes.

The line `include(":app", ":library")` sits in the **settings script** to register projects. The line `implementation(project(":library"))` sits in `:app`'s **project build script** to declare consumption of the library's output. Having two sibling directories does not automatically create a dependency between them.

Run from the root:

~~~bash
gradle projects
gradle :app:tasks
~~~

The path `:app:tasks` is a task path, while `:app` is a project path. Colons do not belong to Java package names or OS directory paths.

## 12. Type-Safe Accessors: Why Does the IDE Suggest `implementation`?

Kotlin DSL is based on static typing. Gradle has a mechanism to generate **type-safe model accessors** for plugin-provided configuration elements that Gradle can know about at the appropriate time.

Example:

~~~kotlin
plugins {
    id("java")
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.14.0")
}
~~~

Because the `java` plugin was applied in the `plugins` block, Gradle knows about the `implementation` configuration and allows Kotlin DSL to call it like a typed function. Similarly, the `application` plugin provides the `application { ... }` extension.

**Important milestone:** Many accessors are determined right after processing `plugins { ... }`, before evaluating the script body. If you create a new configuration later in the script body, a type-safe accessor for that new name typically **does not appear automatically**.

Example:

~~~kotlin
plugins {
    id("java")
}

val reports by configurations.creating

dependencies {
    add("reports", "org.example:tool:1.0")
}
~~~

This illustrates how to **access a configuration by string name** via the `add(...)` API; the `org.example:tool:1.0` coordinates are only for syntax illustration. You should not write `reports("org.example:tool:1.0")` and assume the accessor will exist when the configuration is created after the plugins block.

Another difference: if a plugin is applied late using:

~~~kotlin
apply(plugin = "java")
~~~

then plugin-based accessors such as `implementation(...)` may **not be generated** in the same script. For regular build scripts, use `plugins { id("java") }`. When a type-safe accessor is unavailable, use APIs by name/type, such as `dependencies.add("implementation", "...")` after the plugin has actually created the configuration.

**Practical takeaway:** Messages like `Unresolved reference: implementation`, `Unresolved reference: application`, or `Unresolved reference: java` are usually related to plugins, script scope, accessor generation timing, or API names; do not hastily change them to Groovy syntax.

## 13. Groovy DSL to Kotlin DSL Conversion Table

This table assumes the code is in the right script type and the required plugin has been applied.

| Intent | Groovy DSL (`.gradle`) | Kotlin DSL (`.gradle.kts`) |
| --- | --- | --- |
| Apply Java plugin | `id 'java'` | `id("java")` |
| Set group | `group = 'demo'` | `group = "demo"` |
| Print message | `println 'Hello'` | `println("Hello")` |
| Declare dependency | `implementation 'g:a:1.0'` | `implementation("g:a:1.0")` |
| Project dependency | `implementation project(':library')` | `implementation(project(":library"))` |
| Declare task | `tasks.register('hello') { ... }` | `tasks.register("hello") { ... }` |
| Configure task by name | `tasks.named('test') { ... }` | `tasks.named<Test>("test") { ... }` |
| Find tasks by type | `tasks.withType(JavaCompile).configureEach { ... }` | `tasks.withType<JavaCompile>().configureEach { ... }` |
| Create string | `'test'` or `"test"` | `"test"` |
| Set mainClass | `mainClass = 'demo.Main'` | `mainClass.set("demo.Main")` |
| Set JDK toolchain | `languageVersion = JavaLanguageVersion.of(17)` | `languageVersion.set(JavaLanguageVersion.of(17))` |
| Set task dependency | `dependsOn tasks.named('prepare')` | `dependsOn(tasks.named("prepare"))` |

Do not copy `id 'java'`, `implementation '...'`, or `tasks.register('x')` verbatim into `.gradle.kts`: Kotlin checks syntax and types during script compilation.

Note: Exact names of some DSL properties and assignment syntax may vary depending on Gradle/plugin version. When translating external plugin code, consult the **Kotlin DSL documentation of that specific plugin**, rather than assuming every Groovy closure has a Kotlin method of the same name.

## 14. `if`, `when`, and Collections in Build Scripts

Kotlin allows standard conditionals:

~~~kotlin
val mode = "debug"

if (mode == "release") {
    println("Release mode")
} else {
    println("Debug mode")
}
~~~

Stdout:

~~~text
Debug mode
~~~

You can use `when`:

~~~kotlin
val flavor = "api"
val description = when (flavor) {
    "api" -> "Backend"
    "web" -> "Frontend"
    else -> "Unknown"
}

println(description)
~~~

Stdout:

~~~text
Backend
~~~

With collections:

~~~kotlin
val modules = listOf("app", "library")
val flags = mapOf("integration" to true, "benchmark" to false)

println(modules.first())
println(flags["integration"])
~~~

Stdout:

~~~text
app
true
~~~

These constructs are useful when build logic genuinely needs to make configuration decisions. However, `println` calls placed at the top level of `build.gradle.kts` execute during the **configuration phase**, even when you only invoke `gradle help`. Do not place artifact creation, network calls, or expensive processes inside top-level conditional branches; move work into task actions and declare inputs/outputs.

When conditionals depend on user properties, prefer `providers.gradleProperty(...)` and the Provider model instead of accessing uncontrolled dynamic information, so as not to break the configuration cache.

## 15. Using Imports and Gradle API Types

Kotlin DSL includes many implicit imports from Gradle, but not every class in the JDK and Gradle plugins is automatically imported.

Example:

~~~kotlin
import org.gradle.api.tasks.compile.JavaCompile
import org.gradle.api.tasks.testing.Test
import org.gradle.jvm.tasks.Jar

plugins {
    id("java")
}

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
}

tasks.named<Test>("test") {
    useJUnitPlatform()
}

tasks.named<Jar>("jar") {
    archiveFileName.set("demo.jar")
}
~~~

Explicit imports make examples readable without relying on whether an IDE has suggested them yet. The example applies the `java` plugin because this plugin creates the `test` and `jar` tasks.

For projects with many plugins, check the exact plugin API classes and compatibility with the Gradle version in use. Do not import classes from internal Kotlin DSL APIs to do work that public Gradle APIs already support.

## 16. Common Errors in .gradle.kts and How to Fix Them

### Error 1: `Too many characters in a character literal`

Wrong:

~~~kotlin
val name = 'java'
~~~

Right:

~~~kotlin
val name = "java"
~~~

`'a'` is only for a single `Char` character; `"java"` is a `String`. When migrating from Groovy, most string literals need to be converted to double quotes.

### Error 2: `Unresolved reference: implementation`

If you only have:

~~~kotlin
dependencies {
    implementation("org.apache.commons:commons-lang3:3.14.0")
}
~~~

without applying a plugin that creates the `implementation` configuration, Gradle Kotlin DSL may fail to recognize the call. Fix it by adding the Java plugin in `plugins`:

~~~kotlin
plugins {
    id("java")
}
~~~

Or use the `dependencies.add("implementation", "...")` API **after the configuration exists**. Also check whether you are writing inside `settings.gradle.kts` (which has a different receiver from `build.gradle.kts`).

### Error 3: `Unresolved reference: java` or `application`

These extension blocks are provided by plugins. `java { ... }` requires the Java plugin or a plugin that pulls in the Java plugin; `application { ... }` requires the Application plugin. Correct pattern:

~~~kotlin
plugins {
    id("application")
}

application {
    mainClass.set("demo.Main")
}
~~~

If the plugin is applied via `apply(plugin = "...")` in the script body, type-safe accessors may not be generated; consider the `plugins` block or a typed extension configuration API.

### Error 4: `Type mismatch` When Setting a Managed Property

Wrong when passing the wrong type:

~~~kotlin
java {
    toolchain {
        languageVersion.set(17)
    }
}
~~~

Right:

~~~kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}
~~~

`JavaToolchainSpec.languageVersion` expects a `JavaLanguageVersion` (or a properly typed Provider), not a plain `Int`. Kotlin DSL catches invalid types during script evaluation/compilation.

### Error 5: Referencing a Task Before It Exists

~~~kotlin
tasks.named("unknownTask") {
    description = "..."
}
~~~

`named` does not create a task automatically. Check which plugin creates the task, run `gradle tasks --all`, and verify the task name. If you want to create a new one, use `tasks.register("unknownTask") { ... }`.

### Error 6: Failing to Distinguish Configuration and Execution

~~~kotlin
println("This runs during script configuration")

tasks.register("work") {
    doLast {
        println("This runs when task executes")
    }
}
~~~

Running `gradle help` may print the first line because the script is configured, while not printing the line inside `work`'s `doLast`. Do not conclude that a task ran merely because a log statement in the script appeared.

### Error 7: Calling `Provider.get()` Too Early

When you call `get()` immediately to inspect a value at configuration time, you may accidentally force computation or break lazy configuration design. If one task needs a file from another task, pass the provider/configuration path rather than manually probing for file existence while the build script runs.

### Error 8: Placing `plugins { }` After Arbitrary Top-Level Code

The plugins block has parsing and ordering rules. Typically, place explicit imports (if needed) at the top, followed by `plugins`, and then `group`, `repositories`, `dependencies`, and `tasks`.

### Error 9: Confusing the Kotlin DSL Version with the Kotlin JVM Plugin

Gradle's Kotlin DSL uses the Kotlin toolchain bundled with Gradle to compile scripts. Configuring a project that uses Kotlin source code requires the Kotlin JVM/Multiplatform/Android plugin with an appropriate version. These two things are related but not identical. Having a `.gradle.kts` build script does not mean the project already uses the Kotlin plugin.

### Error 10: Copying Groovy Gradle Plugin Syntax Verbatim

An external plugin's guide might show:

~~~groovy
somePlugin {
    option = 'enabled'
}
~~~

There is no guarantee that mechanically replacing it with the same block name and `option = "enabled"` is valid in Kotlin DSL. Check the extension API, property types, `set` methods, plugin ID, and accessor generation. Kotlin DSL uses static type checking, so places where Groovy works via dynamic dispatch may require explicit APIs.

## 17. How to Self-Verify a .gradle.kts File

When editing a script, follow a practical order:

1. **Correct filename:** `build.gradle.kts` for projects; `settings.gradle.kts` for settings.
2. **Required plugins:** `plugins { id("java") }` or `id("application")` before using `implementation`, `java`, `application`.
3. **Correct Kotlin syntax:** strings use `"..."`; function calls have `(...)`; managed properties use `set(...)` where appropriate.
4. **Correct imports/types:** `JavaCompile`, `Test`, `Jar` require corresponding Gradle types.
5. **Run a lightweight command to check the script:** `gradle help` or `gradle tasks`; this detects configuration errors, though it does not prove Java code compiles.
6. **Run real tasks:** `gradle run`, `gradle test`, or `gradle build` to verify proper end-to-end behavior.

Diagnostic commands:

~~~bash
gradle --console=plain help
gradle --console=plain tasks --all
gradle --console=plain build --stacktrace
gradle --console=plain build --info
~~~

In repositories using the Wrapper, replace `gradle` with `./gradlew` or `gradlew.bat`. For Kotlin syntax errors, errors usually display the line/column position in the `.gradle.kts` file; for plugin/dependency errors, inspect the stacktrace and repository configuration. For Java source errors, look at the `compileJava` task and `javac` messages.

To get code completion and type-safe navigation, open the project in an IDE that supports importing the Gradle model, such as IntelliJ IDEA or Android Studio. If the IDE reports errors while the CLI still builds successfully, re-sync the Gradle project and check the selected Gradle JVM/Wrapper.

## 18. Self-Check Exercises with Answers

### Exercise 1. Convert Groovy Syntax to Kotlin DSL

Given Groovy:

~~~groovy
plugins {
    id 'java'
}
repositories {
    mavenCentral()
}
dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.4'
}
~~~

Convert to Kotlin DSL.

**Answer:**

~~~kotlin
plugins {
    id("java")
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
}
~~~

For tests to execute on JUnit Platform, you also need to configure the `test` task and appropriate runtime engine/launcher as in Section 10.

### Exercise 2. Spot the Type Error

Where is the error in the following snippet?

~~~kotlin
java {
    toolchain {
        languageVersion.set("17")
    }
}
~~~

**Answer:** The value `"17"` is a `String`, not a `JavaLanguageVersion`. Use `languageVersion.set(JavaLanguageVersion.of(17))` in a project with the Java plugin.

### Exercise 3. Determine Execution Timing

~~~kotlin
println("A")

tasks.register("demo") {
    println("B")
    doLast {
        println("C")
    }
}
~~~

Running `gradle --quiet demo`, what is the order of lines printed by the example?

**Answer:** `A`, `B`, `C`. `A` is printed when evaluating the project script; `B` is task configuration logic when the task is realized; `C` is the task action when executed. When running an unrelated task, `B` may not be printed thanks to task configuration avoidance, and `C` does not run.

### Exercise 4. Create a Task Dependency

You have `val check = tasks.register("checkData") { ... }`. To ensure task `publishData` always requires `checkData` first, what is the right statement?

**Answer:**

~~~kotlin
tasks.register("publishData") {
    dependsOn(check)
    doLast {
        println("Publish")
    }
}
~~~

Here `check` is a `TaskProvider`; `get()` is not needed.

### Exercise 5. Why Doesn't `project(":library")` Work?

The `app/build.gradle.kts` script has:

~~~kotlin
dependencies {
    implementation(project(":library"))
}
~~~

However, `settings.gradle.kts` only has `include(":app")`. What needs to be fixed?

**Answer:** Add `include(":library")` to settings and ensure the library's build directory exists and is validly configured. `project(":library")` references a project path, not an arbitrary directory name that can be discovered automatically.

### Exercise 6. Difference Between `val` and `Property<T>`

Consider:

~~~kotlin
val jdk = 17
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(jdk))
    }
}
~~~

Which line declares a Kotlin variable, and which line configures Gradle?

**Answer:** `val jdk = 17` declares a Kotlin value of type `Int`, while `languageVersion.set(...)` sets a value on a managed property of the Java toolchain in Gradle. Both execute during the build configuration phase, but serve different roles.

## 19. Quick Cheat Sheet

| Seen in script | Understand it as |
| --- | --- |
| `plugins { id("java") }` | Apply a Gradle plugin |
| `val name = "app"` | Declare a single-assignment Kotlin variable |
| `name: String` | Explicit type declaration |
| `"Hello, $name"` | Kotlin string interpolation |
| `println("...")` | Call a function with parentheses |
| `repositories { mavenCentral() }` | Repository configuration lambda |
| `dependencies { implementation("g:a:v") }` | Function adding a module dependency to an existing configuration |
| `implementation(project(":library"))` | Add dependency to a subproject in the same build |
| `languageVersion.set(JavaLanguageVersion.of(17))` | Set a managed property with the matching type |
| `providers.gradleProperty("x")` | Provider reading a Gradle project property |
| `layout.buildDirectory.file("x")` | Provider pointing to an output in the build directory |
| `tasks.register("x") { }` | Register a new task, returning a TaskProvider |
| `tasks.named("x") { }` | Configure an existing task |
| `tasks.withType<Test>().configureEach { }` | Lazily configure tasks of a given type |
| `dependsOn(taskProvider)` | Add a task dependency relationship |
| `doLast { ... }` | Add an action that runs during execution |

Remember three core principles throughout: **Kotlin DSL is real Kotlin executed by Gradle in the build context; most DSL blocks are API calls with lambdas; and configuration code must be distinguished from actions that produce outputs.** Once you grasp these three points, reading `.gradle.kts` becomes much easier, and typos, type mismatches, or context errors will have clear solutions.

## Official Documentation

- [Gradle Kotlin DSL Primer](https://docs.gradle.org/current/userguide/kotlin_dsl.html) — syntax, type-safe accessors, and the Provider API.
- [Gradle Kotlin DSL Reference](https://docs.gradle.org/current/kotlin-dsl/index.html) — typed APIs when writing scripts.
- [Gradle: Writing Build Scripts](https://docs.gradle.org/current/userguide/writing_build_scripts.html) — structure, scripts, and project configuration.
- [Gradle: Avoiding Unnecessary Task Configuration](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html) — `register`, `named`, `configureEach`.
- [Gradle: Working With Dependencies](https://docs.gradle.org/current/userguide/declaring_dependencies_basics.html) — declaring various dependency types.
