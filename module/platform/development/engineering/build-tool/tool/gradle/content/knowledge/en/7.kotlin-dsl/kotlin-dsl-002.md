# Lambdas with Receivers and How to Read Typed Configuration Blocks in Gradle Kotlin DSL

## 1. Objectives and the Big Picture

In Gradle Kotlin DSL (`build.gradle.kts`, `settings.gradle.kts`), we often read blocks such as:

~~~kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.register("hello") {
    group = "learning"
    doLast {
        println("Hello Gradle")
    }
}
~~~

The curly braces above are **Kotlin lambda** syntax used by Gradle as a configuration language. A key feature is that in many blocks, we write `group = ...` or `languageVersion.set(...)` without qualifying the object name at the start of the statement. Kotlin enables this through **lambdas with receivers** and Gradle's typed API system.

After this lesson, you should be able to explain: how a regular lambda differs from a lambda with a receiver; which object `this` refers to in each block; why `tasks.register<Copy>` allows calling `from`/`into`; where `java { }` or `implementation(...)` come from; how to trace the signatures of nested blocks; and how to distinguish task configuration from task execution actions.

## 2. Regular Lambdas: Receiving Parameters by Name or `it`

A lambda is a function value. Regular Kotlin example:

~~~kotlin
val upper: (String) -> String = { input ->
    input.uppercase()
}

fun main() {
    println(upper("gradle"))
}
~~~

The function has type `(String) -> String`: it takes a string and returns a string. When run, the program prints:

~~~text
GRADLE
~~~

With a single parameter, Kotlin generally allows using `it`:

~~~kotlin
val upper: (String) -> String = { it.uppercase() }
~~~

Here, `it` is the **lambda parameter**. It is not `this`, and the type `(String) -> String` does not say that the passed string is a receiver.

The following expressions also commonly use the `it` parameter:

~~~kotlin
val doubled = listOf(1, 2, 3).map { it * 2 }
val length = "Gradle".let { it.length }
~~~

`map` accepts a lambda to process each element, and `let` passes the object as a parameter. When reading the DSL, recognize the actual lambda type rather than guessing just from seeing `{ ... }`.

## 3. Lambdas with Receivers: `T.() -> R` Syntax

A lambda with a receiver behaves like an extension function on an object of type `T`:

~~~kotlin
val upper: String.() -> String = {
    uppercase()
}

fun main() {
    println("gradle".upper())
}
~~~

The printed line is `GRADLE`. The type `String.() -> String` means:

- `String` to the left of the dot is the **receiver** type;
- inside the lambda body, `this` is the string acting as the receiver;
- `uppercase()` can be written concisely because it is equivalent to `this.uppercase()`;
- `String` after the arrow is the return type.

In general, `T.() -> Unit` is very common in DSLs: the receiver is the object of type `T` being configured; the lambda does not need to return a meaningful value. `Unit` is the return type for that case.

### 3.1. Writing Your Own DSL Builder in Kotlin

A standalone file named **`ReceiverDemo.kt`**:

~~~kotlin
class Endpoint {
    var host: String = "127.0.0.1"
    var port: Int = 80
}

fun endpoint(configure: Endpoint.() -> Unit): Endpoint {
    return Endpoint().apply(configure)
}

fun main() {
    val api = endpoint {
        host = "api.local"
        port = 9090
    }
    println(api.host + ":" + api.port)
}
~~~

The `endpoint` function creates an `Endpoint`, invokes the lambda with that object as the receiver via `apply`, and returns the configured object. Thus, `host = "api.local"` is equivalent to `this.host = "api.local"` inside the lambda.

If the Kotlin command-line compiler is available:

~~~bash
kotlinc ReceiverDemo.kt -include-runtime -d receiver-demo.jar
java -jar receiver-demo.jar
~~~

Exact output:

~~~text
api.local:9090
~~~

This is a standalone Kotlin example requiring `kotlinc` to run with the commands above. Gradle Kotlin DSL build scripts use a similar language mechanism, but are compiled and executed by Gradle; **Java application projects can fully use `build.gradle.kts`** without converting Java code to Kotlin.

## 4. `this` and `it`: Differing in Both Object and Readability

Compare common Kotlin scope functions:

| Syntax | How the object enters the lambda | How it is accessed |
| --- | --- | --- |
| `obj.let { ... }` | Parameter | `it` or custom parameter name |
| `obj.also { ... }` | Parameter | `it` |
| `obj.apply { ... }` | Receiver | `this` or direct member calls |
| `obj.run { ... }` | Receiver | `this` |
| `with(obj) { ... }` | Receiver | `this` |
| `buildString { ... }` | `StringBuilder` receiver | `append(...)` |
| `endpoint { ... }` in the example above | `Endpoint` receiver | `host`, `port` |

Example:

~~~kotlin
val text = buildString {
    append("Gradle")
    append(" Kotlin DSL")
}
println(text)
~~~

`append` is a member of `StringBuilder`. This is a lambda with a receiver: there is no need for a `builder.append(...)` variable inside the block. Printed result: `Gradle Kotlin DSL`.

Note: **not every curly-brace lambda receives a receiver**. When a piece of documentation is unclear, check the function signature or use the IDE to determine whether it accepts `(T) -> Unit`, `T.() -> Unit`, a Gradle `Action<T>`, or another overload. In Gradle Kotlin DSL, `Action<T>` APIs are often used via lambda-with-receiver syntax or Kotlin DSL helper functions; you must understand the meaning at the call site and the corresponding type.

## 5. In `tasks.register { }`, Which Task Is the Receiver?

Create a Gradle project with a Wrapper and put the entire snippet below into **`build.gradle.kts`**:

~~~kotlin
tasks.register("chao") {
    group = "learning"
    description = "Task receiver example"

    val taskName: String = name

    doLast {
        println("Hello from task " + taskName)
    }
}
~~~

Command to run from the project root directory:

~~~bash
# Linux/macOS
./gradlew -q chao --no-configuration-cache
~~~

~~~powershell
# Windows PowerShell
.\gradlew.bat -q chao --no-configuration-cache
~~~

Line printed by the example's action:

~~~text
Hello from task chao
~~~

Analysis:

1. `tasks` is the project's `TaskContainer`.
2. `register("chao")` **lazily registers a task** named `chao`, returning a `TaskProvider<Task>`; registering alone does not execute the task.
3. The accompanying lambda configures the task; inside this block, the receiver is the `Task` object provided by Gradle when the task is realized/configured.
4. `group`, `description`, and `name` are members of `Task`, so you do not need to write `this.group` or `this.name`.
5. `val taskName = name` reads the task name during configuration time.
6. `doLast { ... }` **adds an action** to run when the task executes. Code inside the action does not run merely because Gradle configures the task.

`--no-configuration-cache` makes the experiment easier to observe at configuration time; when the Configuration Cache is reused, Gradle may not re-evaluate the script as in the initial run.

**Common pitfall:** both the configuration lambda and the action lambda can use receiver syntax, but **the API accepting the lambda determines its meaning and execution timing**. You cannot conclude that every `println` inside `tasks.register { ... }` runs when the task executes.

## 6. Generic Types Determine Block Members: `register<Copy>`

From generic `Task` to a specific task type:

~~~kotlin
import org.gradle.api.tasks.Copy

tasks.register<Copy>("copyDocs") {
    group = "documentation"
    description = "Copy docs into the build directory"

    from("docs")
    into(layout.buildDirectory.dir("docs-copy"))
}
~~~

This is the content of a **standalone `build.gradle.kts`** file. Read it as follows:

- `tasks.register<Copy>("copyDocs")` registers a task named `copyDocs` with type `Copy`; the result is a `TaskProvider<Copy>`.
- `<Copy>` is a Kotlin **generic type argument**, telling Gradle Kotlin DSL the type of the task object the lambda is configuring.
- The receiver inside the configuration block is typed as `Copy`, so `from(...)` and `into(...)` can be called directly. They belong to the copy configuration API.
- `from("docs")` sets the source, and `into(...)` sets the destination as a subdirectory inside the build directory.
- These two methods **do not copy files yet**. Copying is an existing action of the `Copy` task type, occurring when Gradle executes the task.

After creating `docs/readme.txt`, run:

~~~bash
./gradlew copyDocs
~~~

Normally, the file is copied to `build/docs-copy/readme.txt` if the build directory remains at its default. If the source has no files, the task may enter a no-source state and produce no output.

If you replace `tasks.register<Copy>` with:

~~~kotlin
tasks.register("copyDocs") {
    from("docs")
}
~~~

then the code above can fail with `Unresolved reference: from`, because the receiver is now a plain `Task`, which does not provide the `CopySpec.from` API. This is a classic example of why you **must know the receiver's type before reading members inside a block**.

## 7. `tasks.named<Test>` and `configureEach`: Typed Configuration, Still Lazy

The Java plugin provides a `test` task of type `Test`. Typed configuration:

~~~kotlin
import org.gradle.api.tasks.testing.Test

plugins {
    java
}

tasks.named<Test>("test") {
    useJUnitPlatform()
    description = "Run tests on JUnit Platform"
}
~~~

Meaning:

- `plugins { java }` applies the Java plugin, creating the `test` task, Java extension, and several configurations.
- `tasks.named<Test>("test")` references an **already-registered** task by name and type, preserving provider-based configuration.
- Inside the lambda, the receiver is known to be `Test`, so `useJUnitPlatform()` is a valid call to **configure** the test task.
- Calling `useJUnitPlatform()` does not install JUnit itself and does not run tests at configuration time. To actually run tests, you need appropriate dependencies and test classes.

If you want to configure every task of type `Test` (including tasks added later by plugins):

~~~kotlin
tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
~~~

`configureEach` lazily configures elements of type `Test`. Do not use `tasks.getByName("test")` or `tasks.create(...)` just to configure when suitable provider/lazy APIs exist.

| API | Scope | What to note |
| --- | --- | --- |
| `tasks.register("x")` | Register a new task | Receiver is the default task type if no generic is specified |
| `tasks.register<Copy>("x")` | Register a new task of type `Copy` | Provides `Copy`-specific APIs |
| `tasks.named<Test>("test")` | Configure an already-registered task named `test` | Both name and type must match |
| `tasks.withType<Test>().configureEach` | Configure tasks of type `Test` | Used for shared rules while staying lazy |
| `TaskProvider<T>` | Handle for task `T` | Supports configuration without fetching the task object immediately |

**Registered vs. realized vs. executed:** a task can be registered without having been created/configured yet; it can be realized/configured without being selected to run its actions. Do not conflate these three states into one.

## 8. Nested Lambdas: Receivers Change at Each Level

Consider the Kotlin DSL snippet (`build.gradle.kts` file):

~~~kotlin
import org.gradle.jvm.toolchain.JavaLanguageVersion

plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}
~~~

There are three key layers:

~~~text
Build script
  java { ... }                      receiver: JavaPluginExtension
    toolchain { ... }               receiver: JavaToolchainSpec
      languageVersion.set(...)      Property<JavaLanguageVersion>
~~~

The `java { ... }` block configures the **Java extension** provided by the Java plugin. The `toolchain { ... }` block configures the toolchain object of type `JavaToolchainSpec`. The `languageVersion` property resides on the toolchain receiver; the `set(...)` call configures a `Property<JavaLanguageVersion>`.

When encountering an unqualified name, Kotlin resolves it by available types and scopes, usually preferring the nearest matching context. Nested lambdas can have **multiple implicit receivers**; a DSL may apply `@DslMarker` to restrict accessing outer receivers. Do not assume `this` is always `Project`, the Java extension, or `Task`: identify *which block created the lambda you are reading*.

For example, `group` at the project script level may be a `Project` property, whereas `group` inside a task configuration block is a `Task` property. Identical names **do not guarantee the same object**.

### 8.1. Combining Receiver Lambdas with Parameter Lambdas

~~~kotlin
tasks.register("distinguish") {
    val currentName = name               // Task receiver
    val numbers = listOf(1, 2, 3)
    val doubled = numbers.map { it * 2 }  // it is the parameter of map

    doLast {
        println(currentName)
        println(doubled.joinToString(","))
    }
}
~~~

If you run `./gradlew -q distinguish --no-configuration-cache`, the lines printed by the action are:

~~~text
distinguish
2,4,6
~~~

In `map { it * 2 }`, `it` is the list element, not the task. `name` in the outer block comes from the `Task` receiver. To avoid ambiguity when nesting multiple receivers, store needed values in clearly named variables like `currentName`.

When writing larger build logic, avoid capturing `Project`/script state inside `doLast` actions as it may be incompatible with the Configuration Cache. Use properties/providers and custom task types with explicit inputs and outputs.

## 9. Type-Safe Accessors: Where `java { }` and `implementation(...)` Come From

Another feature of Gradle Kotlin DSL is **type-safe model accessors**: Gradle can generate typed functions/properties to access model elements contributed by plugins.

Example:

~~~kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
}
~~~

- `java` in `plugins` is how the Java plugin is applied via Kotlin DSL.
- `testImplementation(...)` is an accessor for the dependency configuration provided by the Java plugin.
- `java { ... }` in the previous section is an accessor for the Java extension.
- `mavenCentral()` is an API of the repository handler, not a Kotlin keyword.

These names **do not automatically exist in every script**. Kotlin DSL generates many accessors based on model elements known **after the `plugins { ... }` block**. If a plugin is applied late via `apply(plugin = "java")` or an element is created dynamically after accessor generation, the concise accessor may not be available.

Example using the explicit dependency container API:

~~~kotlin
dependencies {
    add("testImplementation", "org.junit.jupiter:junit-jupiter:5.11.4")
}
~~~

This is a snippet: it only works when the `testImplementation` configuration **already exists**. `add` does not replace applying the plugin that creates the corresponding configuration.

If the Java extension already exists but the `java { ... }` accessor is unavailable in the current script context, the typed API can be used:

~~~kotlin
import org.gradle.api.plugins.JavaPluginExtension
import org.gradle.jvm.toolchain.JavaLanguageVersion

// Only use after the Java plugin has been applied.
extensions.configure<JavaPluginExtension> {
    toolchain.languageVersion.set(JavaLanguageVersion.of(17))
}
~~~

This is a context-dependent snippet, not a full standalone script.

**How to fix `Unresolved reference` errors:** verify the right plugin, whether the file is `build.gradle.kts` or `settings.gradle.kts`, whether the model has created the extension/configuration yet, exact names and types, Gradle Wrapper version, imports, and overloads. Mechanically converting from Groovy to Kotlin by merely adding parentheses is often insufficient.

## 10. Receiver, Extension, Task Type, Provider: Do Not Conflate Them

| Concept | Example | Role |
| --- | --- | --- |
| Receiver | `Task` in `tasks.register("x") { ... }` | Object on which the lambda operates directly |
| Extension | Java extension in `java { ... }` | Configuration object attached to the project by a plugin |
| Task type | `Copy`, `Test` | Type providing properties and task actions/behavior |
| `TaskProvider<T>` | Return value of `tasks.register<Copy>` | Reference to configure/fetch a task lazily |
| `Property<T>` | `languageVersion` | Managed value, configurable via `set` |
| `Provider<T>` | `layout.buildDirectory.dir("x")` | Source of a value supplied/computed when needed |
| Type-safe accessor | `java { }`, `testImplementation(...)` | Typed syntax to access the Gradle model |

Example:

~~~kotlin
import org.gradle.api.tasks.Copy

val outputDir = layout.buildDirectory.dir("generated-docs")

tasks.register<Copy>("copyDocs") {
    from("docs")
    into(outputDir)
}
~~~

`outputDir` is a provider pointing to a directory in build output. The `Copy` receiver has `from` and `into` APIs. Calling `into(outputDir)` configures the destination from the provider; it does not mean every value has already been read or created.

Many Gradle APIs expose `Property<T>` to allow lazy configuration. When you see `someProperty.set(provider)`, keep passing the provider if the API supports it rather than calling `provider.get()` prematurely. Calling `get()` at the wrong time can break laziness or make the build sensitive to configuration order.

## 11. Distinguishing Configuration and Execution Even When Both Use Lambdas

~~~kotlin
tasks.register("demo") {
    println("CONFIG: configuring task")

    doLast {
        println("ACTION: executing task")
    }
}
~~~

The first line sits directly inside the **configuration** lambda and may run when the task is realized. The second line sits inside an action registered by `doLast`, which only runs during task execution and only if the task is not skipped by Gradle conditions.

Run these commands:

~~~bash
./gradlew -q help --no-configuration-cache
./gradlew -q demo --no-configuration-cache
./gradlew demo --dry-run --no-configuration-cache
~~~

- With `help`, task `demo` is typically not realized if the project is simple and no other plugin touches the task. Therefore, you may not see the task's `CONFIG` line and will not see the action.
- With `demo`, Gradle needs to configure the task and, during normal execution, will print both lines.
- With `--dry-run`, Gradle still builds the task graph and may run configuration code, but skips task actions; the `ACTION` line will not be printed by the example.

`UP-TO-DATE`, `FROM-CACHE`, `SKIPPED`, `NO-SOURCE`, or the Configuration Cache can change which code runs or repeats. Distinguish **task configuration time** from **action execution time**, rather than treating a single run's log as an absolute rule for every build.

## 12. Comparison with Groovy DSL for Reading Bilingual Documentation

Gradle supports both Groovy DSL and Kotlin DSL. Groovy DSL often uses closures with flexible delegate mechanics; Kotlin DSL relies on Kotlin types, receiver lambdas, and Gradle APIs. Both styles configure the same build model, but have different syntax and type-checking rules.

**Groovy DSL – `build.gradle`:**

~~~groovy
plugins {
    id 'java'
}

tasks.register('copyDocs', Copy) {
    from 'docs'
    into layout.buildDirectory.dir('docs-copy')
}
~~~

**Kotlin DSL – `build.gradle.kts`:**

~~~kotlin
import org.gradle.api.tasks.Copy

plugins {
    java
}

tasks.register<Copy>("copyDocs") {
    from("docs")
    into(layout.buildDirectory.dir("docs-copy"))
}
~~~

In the Kotlin example, `<Copy>` is a generic type; the `from` and `into` calls are resolved against typed APIs. Groovy often omits parentheses and uses dynamic resolution; do not treat Groovy closure delegates as identical to Kotlin receivers.

When translating a Groovy snippet to Kotlin, check: double-quoted strings, parentheses, generic types, method overloads, how `Property<T>` is configured, and plugin application order. Do not merely replace `'...'` with `"..."`.

## 13. How to Read an Unfamiliar Configuration Block from Gradle Docs

Suppose you encounter an unfamiliar example:

~~~kotlin
tasks.register<Copy>("backup") {
    from("docs")
    into(layout.buildDirectory.dir("backup"))
}
~~~

Apply a six-step sequence:

1. **Identify the outermost object:** `tasks` is a `TaskContainer`; `register` is an operation on the container.
2. **Read arguments and generics:** `"backup"` is the task name, `Copy` is the type.
3. **Determine the lambda receiver:** the task has type `Copy`, so look for members on this type or its interfaces/supertypes.
4. **Look up methods/members:** `from` and `into` belong to `CopySpec` configuration logic, accepting source and destination; they do not copy immediately.
5. **Check the return value:** `register` returns a `TaskProvider<Copy>` for lazy configuration.
6. **Determine execution timing:** the `register` block configures the task when realized; the `Copy` action performs work when Gradle executes it.

In the IDE, use *Go to Definition*, *Quick Documentation*, and type hints to inspect the signatures of `register`, `named`, `configureEach`, and properties. When an API has multiple overloads, verify you select the exact version and types in use.

Also ask: which plugin creates the task/extension? Is the block inside `build.gradle.kts`, `settings.gradle.kts`, or a precompiled script plugin? Are accessors generated in that context? These questions usually explain most `Unresolved reference` errors.

## 14. Common Errors and How to Handle Them

| Symptom | Typical Cause | Solution |
| --- | --- | --- |
| `Unresolved reference: from` | Receiver is `Task` instead of `Copy` | Use `register<Copy>` or `named<Copy>` appropriately |
| `Unresolved reference: useJUnitPlatform` | Receiver is not typed as `Test` | Check the Java plugin and configure via `named<Test>` / `withType<Test>` |
| `Unresolved reference: java` | Java extension not applied or accessor not generated | Check `plugins { java }`; consider `extensions.configure<JavaPluginExtension>` |
| `Unresolved reference: testImplementation` | Configuration/accessor does not exist in that context | Check plugin, application method, and actual configuration |
| Expecting `it` inside `java { ... }` | Confusing a receiver lambda with a parameter lambda | Check signature and use `this` or direct member calls |
| `this` accesses the wrong member | Multiple nested receivers, name shadowed | Identify the nearest receiver and use explicit variables |
| Direct assignment to `Property<T>` gives type error | API expects a property/provider rather than a plain primitive type | Use `.set(...)` with the right type, preferring a provider if available |
| Task is configured even though its action did not run | Task was realized due to graph or plugin | Distinguish configuration code from `doLast` and test with `--dry-run` |
| Configuration script is heavy/slow | Performing I/O inside configuration blocks, forcing eager tasks | Move work into task actions/custom tasks, use providers/lazy APIs |
| Configuration Cache does not work | Action captures `Project`/script object or accesses unsupported state | Use managed input/output properties, follow cache rules |
| Copying Groovy snippet reports `Unexpected tokens` | Wrong parentheses, strings, or Kotlin API types | Read the Kotlin tab in docs and check overloads |

## 15. Self-Check Exercises

**Exercise A.** Does `listOf(1, 2).map { it + 1 }` have a receiver of type `Int`?  
**Answer:** No. `it` is the lambda parameter for each element.

**Exercise B.** Why don't we need a variable `endpoint.host` inside `endpoint { host = "x" }`?  
**Answer:** The function takes `Endpoint.() -> Unit`, so `this` inside the block is the `Endpoint` object.

**Exercise C.** In `tasks.register<Copy>("copyDocs") { from("docs") }`, which type does `from` belong to?  
**Answer:** `Copy` provides configuration APIs via `CopySpec`; the `<Copy>` generic specifies that the task receiver has those members.

**Exercise D.** In `java { toolchain { languageVersion.set(...) } }`, what is the nearest receiver of `languageVersion`?  
**Answer:** `JavaToolchainSpec`.

**Exercise E.** Given `tasks.register("x") { println("A"); doLast { println("B") } }`, does line `A` have to wait until action execution?  
**Answer:** No; it sits in task configuration code and runs when the task is realized. Line `B` is an action and requires the task to be executed.

**Exercise F.** How do `tasks.named<Test>("test")` and `tasks.withType<Test>().configureEach` differ?  
**Answer:** One configures the task named `test` by name; the other configures tasks of type `Test` in the container.

**Exercise G.** Why is `testImplementation(...)` valid when applying the Java plugin in `plugins { }`, yet may fail in another script?  
**Answer:** Accessors are generated based on the available model/plugins and each script's context; check plugin and timing.

**Exercise H.** If you want to verify for yourself what receiver a block uses, what should you do first?  
**Answer:** Read the function/overload signature in the Gradle Kotlin DSL API or IDE, then identify the generic type, extension/task type, and the plugin providing it.

## 16. Official Documentation and Further Reading

- [Gradle Kotlin DSL Primer](https://docs.gradle.org/current/userguide/kotlin_dsl.html): Kotlin DSL fundamentals, model accessors, and typed DSL considerations.
- [Gradle Kotlin DSL API](https://docs.gradle.org/current/kotlin-dsl/): look up overloads, receiver types, helper functions, and exact signatures.
- [Gradle Build Lifecycle](https://docs.gradle.org/current/userguide/build_lifecycle.html): distinguishing configuration and execution.
- [Task Configuration Avoidance](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html): `register`, `named`, `TaskProvider`, `configureEach`.
- [Gradle Tasks](https://docs.gradle.org/current/userguide/more_about_tasks.html): task types, actions, dependencies, and configuration.
- [Kotlin: Lambdas](https://kotlinlang.org/docs/lambdas.html): function types and function types with receivers.
- [Kotlin: Scope Functions](https://kotlinlang.org/docs/scope-functions.html): differences between `this` and `it`, `apply`/`run`/`with`/`let`/`also`.

**Key takeaway:** When looking at a Kotlin DSL configuration block, find the **receiver type**, the **API accepting the lambda**, the **plugin or task type creating the object**, the **origin of type-safe accessors**, and **when the code runs**. Understanding these helps you read Gradle documentation accurately and spot errors yourself without copying templates blindly.
