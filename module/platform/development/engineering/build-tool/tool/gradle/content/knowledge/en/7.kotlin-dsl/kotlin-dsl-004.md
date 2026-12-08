# Accessing Tasks, Extensions, and Containers with Typed APIs in Gradle Kotlin DSL

## 1. Why Typed Access Matters

When working with Gradle, we often want answers to very concrete questions: "Where is the Java compilation task?", "How do I change the Java toolchain?", "Which directory does the `main` source set read from?", "How do I register a new `Copy` task while still leveraging `Copy`'s properties?".

In Gradle Kotlin DSL (`build.gradle.kts`), these elements belong to a **typed object model**:

- **Task:** work Gradle can process, such as `compileJava`, `test`, `jar`, or a custom `Copy`.
- **Extension:** a configuration object added to a project by a plugin or build script, such as `java` provided by the Java plugin.
- **Container:** a collection of named objects such as `tasks`, `sourceSets`, and `configurations`, providing APIs to register, look up, and configure elements.
- **Provider/Property:** a representation of a reference to an object or value that can be supplied later, helping Gradle defer configuration work and link data between tasks.

Instead of manipulating a dynamic property map or casting manually, you can use explicitly typed APIs such as:

```kotlin
tasks.named<JavaCompile>("compileJava") {
    options.encoding = "UTF-8"
}

extensions.configure<JavaPluginExtension> {
    toolchain.languageVersion.set(JavaLanguageVersion.of(17))
}

sourceSets.named("main") {
    java.srcDir("src/extra/java")
}
```

These are **three illustrative snippets for a project that has already applied the `java` plugin**. The `JavaCompile` and `JavaPluginExtension` types must be imported in contexts without matching implicit imports; Section 8 provides a complete standalone `build.gradle.kts` file.

Typed APIs let the IDE suggest methods/properties and catch many syntax or type mismatches at build-script compile time. However, **string names like `"compileJava"` remain data**: if you misspell a name, Gradle usually detects it only during lookup/configuration. Being "typed" does not mean every name or every execution condition is statically checked.

## 2. From `plugins` to the Typed Model

Start with a `build.gradle.kts` file:

```kotlin
plugins {
    java
}
```

When the Java plugin is applied, the project gains:

| Element | Nature | Kotlin DSL Access Example |
| --- | --- | --- |
| `java` | Extension configuring Java toolchain, source JARs, etc. | `java { ... }` |
| `sourceSets` | Container of source sets like `main` and `test` | `sourceSets.named("main")` |
| `tasks` | Task container of the project | `tasks.named<JavaCompile>("compileJava")` |
| `configurations` | Dependency configuration container | `configurations.named("testImplementation")` |
| `dependencies` | Dependency declaration handler | `dependencies { testImplementation("...") }` |

Not all of the objects above are created from scratch by the Java plugin: for example, `tasks` and `configurations` are part of the Project model, while the plugin adds specific tasks, configurations, and extensions. The Java plugin makes Java-related names meaningful in the project.

Gradle Kotlin DSL provides two typed access styles to distinguish:

1. **Auto-generated accessors (type-safe model accessors):** For example, `java { ... }` or `sourceSets { ... }`. Gradle generates functions/properties based on the model known after processing the `plugins` block.
2. **Explicitly typed APIs:** For example, `extensions.configure<JavaPluginExtension> { ... }` and `tasks.named<JavaCompile>("compileJava")`. You specify the exact type Gradle must find/configure.

Both approaches can configure the same object. Accessors are concise when available; explicit APIs are very useful in shared logic, plugins, dynamic access scenarios, or places where the IDE cannot find an accessor.

**Core point:** In Kotlin DSL, auto-generated accessors are based on the project model known **after the `plugins` block**, not because a string name appears anywhere in the script. Specifically, a plugin applied only via `apply(plugin = "java")` in the script body does not make Gradle regenerate the `java { ... }` accessor for that same script. When encountering this case, move the plugin into `plugins` if appropriate, or use explicit APIs after the plugin has been applied.

## 3. Typed Tasks: `tasks.named<T>`, `tasks.register<T>`, and `tasks.withType<T>`

The `tasks` container belongs to the project and holds named tasks. The `JavaCompile` task type has Java compilation options; `Test` has test execution APIs; `Copy` has file-copying APIs. Knowing the type gives access to specialized APIs rather than just the properties of the general `Task` type.

### 3.1. Configuring an Existing Task with `named<T>`

```kotlin
import org.gradle.api.tasks.compile.JavaCompile

plugins {
    java
}

tasks.named<JavaCompile>("compileJava") {
    options.encoding = "UTF-8"
}
```

Meaning:

- The Java plugin provides the `compileJava` task when using the default Java source set.
- `named<JavaCompile>("compileJava")` returns a `TaskProvider<JavaCompile>` to configure the task as needed.
- Inside the configuration block, Kotlin knows the object is `JavaCompile`, so the `options.encoding` property is available.
- Using `named` does not ask Gradle to execute `compileJava`. It only references/configures an already-registered task.

For the test task created by the Java plugin, use the exact type:

```kotlin
import org.gradle.api.tasks.testing.Test

tasks.named<Test>("test") {
    useJUnitPlatform()
}
```

This snippet **only configures how tests run**; for JUnit 5 to work, the project also needs appropriate JUnit dependencies declared. If you write `tasks.named("test") { useJUnitPlatform() }`, Kotlin may not find the specialized method because the receiver is then only known as `Task`. The `<Test>` type argument clarifies the API needed in the block.

### 3.2. Registering a New Typed Task with `register<T>`

```kotlin
import org.gradle.api.tasks.Copy

val stageDocs = tasks.register<Copy>("stageDocs") {
    group = "documentation"
    description = "Copy docs into the build directory"

    from(layout.projectDirectory.file("docs/guide.txt"))
    into(layout.buildDirectory.dir("staged-docs"))
}
```

`stageDocs` is a `TaskProvider<Copy>`, not the result of copied files. The `from` and `into` methods are available because the task has type `Copy`. Declaring `layout.buildDirectory.dir(...)` uses a Gradle-provided object to represent output inside the build directory instead of hardcoded absolute paths.

Another task can depend on that provider:

```kotlin
tasks.register("prepareStudy") {
    dependsOn(stageDocs)
    doLast {
        println("Docs prepared")
    }
}
```

If you run `prepareStudy`, Gradle handles `stageDocs` first thanks to `dependsOn(stageDocs)`. When merely reading or configuring the script, the copy action has not happened yet.

### 3.3. Configuring All Tasks of a Type with `withType<T>().configureEach`

```kotlin
import org.gradle.api.tasks.compile.JavaCompile

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
}
```

Differences from `named`:

- `named("compileJava")` targets **a single named task**; that task must exist upon lookup.
- `withType<JavaCompile>()` selects the **set of tasks matching the type**, such as main compilation, test compilation, and any additionally registered Java compile tasks.
- `configureEach` establishes a configuration rule on demand for matching elements without proactively realizing all tasks during configuration.

This is usually the right choice for shared conventions across multiple tasks, though it may affect more tasks than expected. If you only want to adjust `main`, use `tasks.named<JavaCompile>("compileJava")`.

### 3.4. Why Avoid `getByName`/`create` When Unnecessary?

Comparison:

| API | Suitable Case | Note |
| --- | --- | --- |
| `tasks.named<T>("x")` | Task already registered; need to configure or keep provider | Does not immediately demand the task instance |
| `tasks.register<T>("x")` | Register a new typed task | Enables on-demand configuration |
| `tasks.withType<T>().configureEach` | Apply rules to tasks of the same type | Does not force all matching tasks to be realized immediately |
| `tasks.getByName("x")` | Actually need the task object at configuration time | May realize the task eagerly |
| `tasks.create("x")` | Legacy direct task creation API | Prefer `register` for new tasks |
| `provider.get()` | Need the actual value/object immediately on read | Calling too early can lose laziness |

Not every call to `get()` is wrong; what to avoid is **forcing retrieval of the object or value before Gradle actually needs it**. Referencing providers and configuring via typed APIs is both clearer and better aligned with Gradle's optimization model.

## 4. Typed Extensions: `java { }` and `extensions.getByType<T>()`

An **extension** is a configuration object attached to a Gradle model, most commonly a project. For example, the Java plugin provides `JavaPluginExtension` to configure the Java toolchain and related options.

Concise form via accessor:

```kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
    withSourcesJar()
}
```

Here `java { }` is the accessor for the plugin-added extension, and `toolchain.languageVersion` is its corresponding typed property. `languageVersion.set(...)` sets the Java 17 requirement on the toolchain following the Provider API model; for Gradle to actually locate a suitable JDK, the environment needs the JDK or a toolchain provisioning resolver configured.

When direct typed access is needed, the equivalent syntax is:

```kotlin
import org.gradle.api.plugins.JavaPluginExtension

extensions.configure<JavaPluginExtension> {
    toolchain.languageVersion.set(JavaLanguageVersion.of(17))
    withSourcesJar()
}
```

Both styles target the project's Java configuration object. **Do not place both blocks with conflicting values** without reason. Pick whichever is most readable for the context.

You can also retrieve the extension object itself:

```kotlin
import org.gradle.api.plugins.JavaPluginExtension

val javaExtension: JavaPluginExtension =
    extensions.getByType<JavaPluginExtension>()

javaExtension.toolchain.languageVersion.set(JavaLanguageVersion.of(17))
```

Here `getByType` looks up the extension of the requested type; if absent, it throws an error. When a plugin is optional, `findByType<JavaPluginExtension>()` lets you check for a null result. Do not use `getByType` and assume the object is guaranteed to exist in every project.

### Extensions Created by the Build Script Itself

Suppose you want to declare a lesson headline as a custom extension:

```kotlin
import org.gradle.api.provider.Property

abstract class LessonOptions {
    abstract val headline: Property<String>
}

val lessonOptions =
    extensions.create("lessonOptions", LessonOptions::class.java)

lessonOptions.headline.convention("Kotlin DSL typed API")
lessonOptions.headline.set("Typed Gradle API")
```

This is a **code snippet that can be added to the body of `build.gradle.kts`**, after plugin declarations; Gradle manages the `Property<String>` on the abstract class it instantiates. `convention` sets the default value, while `set` sets the current configured value.

Common pitfall: because `lessonOptions` is created in the **same script body**, do not assume an auto-generated `lessonOptions { ... }` accessor is immediately available there. Accessing it via the `lessonOptions` variable or the `extensions` API is clearer. When an extension is published early enough by a plugin during schema generation for a consuming script, the corresponding accessor can appear.

You can configure the extension by type after it has been created:

```kotlin
extensions.configure<LessonOptions> {
    headline.set("Content from extension")
}
```

This statement requires an existing `LessonOptions` extension in the project's container. When multiple objects share the same type under different names, identify the exact object/access path to avoid confusion.

## 5. Typed Containers: Collections of Objects Managed by Name

A **container** is not a single task, but a collection of Gradle-managed objects. A common container type is `NamedDomainObjectContainer<T>`: named elements of type `T`.

Examples worth remembering:

| Container | Typical Elements | Common Operations |
| --- | --- | --- |
| `tasks` | `Task`, `JavaCompile`, `Test`, `Copy`... | `named`, `register`, `withType` |
| `sourceSets` | `SourceSet` such as `main`, `test` | `named`, `create`, `configureEach` |
| `configurations` | `Configuration` such as `compileClasspath`, `testImplementation` | `named`, `register` (when a new configuration is needed) |
| Plugin-defined container | A named element type for that plugin | API depends on type and plugin contract |

The **task container** can manage `TaskProvider`s; do not mechanically assume every container is identical to `TaskContainer`. Still, the general mindset is using **element type + name + appropriate configuration API**.

### 5.1. Accessing a Source Set with `named`

When a project applies the Java plugin:

```kotlin
sourceSets {
    named("main") {
        java.srcDir("src/extra/java")
    }

    named("test") {
        resources.srcDir("src/test/fixtures")
    }
}
```

`sourceSets` is the accessor for `SourceSetContainer`. Inside `named("main") { ... }`, the receiver is known to be a `SourceSet`, so the `java` and `resources` properties provide APIs to add source directories.

- `srcDir(...)` **adds** a directory to the corresponding source set; it does not remove the default `src/main/java` or `src/test/resources`.
- `sourceSets.named("main")` only references an existing source set; misspelling the name causes a lookup failure during configuration.
- Registering or creating another source set, such as `integrationTest`, requires setting up appropriate classpaths and tasks; merely adding a directory will not automatically make the Java plugin run integration tests.

You can also access the container with an explicit type when the `sourceSets` accessor is unavailable:

```kotlin
import org.gradle.api.tasks.SourceSetContainer

val sourceSetContainer = extensions.getByType<SourceSetContainer>()

sourceSetContainer.named("main") {
    java.srcDir("src/extra/java")
}
```

The `SourceSetContainer` type is provided by the Java plugin, so ensure the plugin has been applied before looking up this extension.

### 5.2. Accessing Dependency Configurations via Container

```kotlin
val testImplementationConfiguration =
    configurations.named("testImplementation")
```

The return value is a provider of a `Configuration`. The `testImplementation` configuration is typically added by the Java plugin; it represents the group of dependencies needed to compile/run tests, **not an executable task**.

To declare dependencies, use the DSL created once the Java plugin is applied:

```kotlin
repositories {
    mavenCentral()
}

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.10.2")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher:1.10.2")
}
```

If writing shared logic without the `testImplementation(...)` accessor, use the generic dependency handler API, such as `dependencies.add("testImplementation", "org.junit.jupiter:junit-jupiter:5.10.2")` after that configuration exists. Do not confuse `configurations.named("testImplementation")` with a command that makes Gradle download dependencies immediately: it only obtains a reference to a configuration.

### 5.3. Distinguishing `named`, `register`, and `create`

- **`named("x")`:** finds and configures an already-registered named element; useful when a plugin has already created the object.
- **`register("x")`:** registers a new element under the lazy/deferred model where supported by the container; suitable for tasks and corresponding containers.
- **`create("x")`:** creates the element directly; in containers supporting both approaches, this can cause the object to be created/configured eagerly.
- **`configureEach { ... }`:** applies configuration to collection elements on demand, rather than forcing all objects to be realized immediately just to iterate over them.

Which APIs are actually available depends on the container type. Do not assume any arbitrary container has all the methods of `TaskContainer`.

## 6. `Provider<T>` and `Property<T>`: Connecting Components While Preserving Laziness

When encountering typed APIs in Gradle Kotlin DSL, learners often see `Property<String>`, `Provider<Directory>`, `TaskProvider<Copy>`, etc. They preserve **value type** information and let Gradle supply/evaluate values when needed.

Example:

```kotlin
val docsOutput = layout.buildDirectory.dir("staged-docs")

tasks.register<Copy>("stageDocs") {
    from(layout.projectDirectory.file("docs/guide.txt"))
    into(docsOutput)
}
```

`docsOutput` is a provider of a directory under `build`. Gradle can use that provider as the task's output path without manually concatenating strings from the working path.

Distinguishing methods:

| Method | Meaning |
| --- | --- |
| `property.set(value)` | Sets a value or a provider supplying the value |
| `property.convention(value)` | Sets a default value that can be overridden by explicit configuration |
| `provider.map { ... }` | Creates a new provider by transforming the value |
| `provider.flatMap { ... }` | Creates a new provider when the transformation returns another provider |
| `provider.get()` | Requests the current value; may force the value to be computed or the object realized |

Provider transformation example:

```kotlin
val title: Provider<String> = providers.provider {
    "Gradle Kotlin DSL"
}

val upperTitle: Provider<String> = title.map { it.uppercase() }
```

This is illustrative code placed in `build.gradle.kts` or Gradle logic with `import org.gradle.api.provider.Provider` as needed. It establishes a relationship between a provider and a value. Avoid overusing `get()` at configuration level, as doing so can force premature evaluation, reduce laziness benefits, or create conditions incompatible with the configuration cache.

**Data relationships and ordering relationships are two related concerns:** use `dependsOn` to specify tasks that must run beforehand; use inputs/outputs and providers to express files/values consumed by a task. If task A creates a file for task B, best practice is to pass task A's output provider to B when the API supports it, rather than hardcoding filenames and hoping A has already run.

## 7. Auto-Generated Accessors: When Are They Present and When Not?

In Kotlin DSL, names like `java`, `sourceSets`, `implementation`, and certain plugin-created task/configuration accessors are provided by Gradle based on the model knowable at script compile time.

You can visualize it as:

```text
plugins { java }
       |
       v
Apply plugin during schema determination phase
       |
       v
Gradle knows java extension, sourceSets, configurations, tasks...
       |
       v
Generate type-safe accessors for matching elements
       |
       v
Compile the rest of build.gradle.kts
       |
       v
java { ... }, sourceSets { ... }, testImplementation(...) are usable
```

Meanwhile:

```kotlin
// Snippet illustrating a scenario where accessors are hard to use:
apply(plugin = "java")
```

The script body is compiled against the previously established schema; applying a plugin late does not guarantee `java { ... }` or `sourceSets { ... }` are generated for the current script. To configure the Java plugin when you must apply it via `apply`, call explicit APIs **after the plugin has been applied**:

```kotlin
import org.gradle.api.plugins.JavaPluginExtension

apply(plugin = "java")

extensions.configure<JavaPluginExtension> {
    toolchain.languageVersion.set(JavaLanguageVersion.of(17))
}
```

This snippet is an **alternative** to `plugins { java }` in a separate script; do not copy both plugin application approaches into the same example without reason.

A similar case occurs with extensions or tasks created in the script body. If a custom plugin publishes extensions/tasks from the `plugins` block, Gradle can generate accessors. If you create them after the schema has been determined, use variables holding the objects or APIs such as `extensions.getByType<T>()` and `tasks.named<T>(...)`. This is why `extensions.configure<SomeExtension>` syntax matters even if you are used to writing short DSL blocks.

**Limitation to understand:** Accessors help access a portion of the model with known names and types; they do not make dynamic data, user-supplied name strings, or custom plugin behavior completely compile-time safe.

## 8. Complete Runnable Project: Typed Tasks, Extensions, and Source-Set Containers

This example uses **Gradle Kotlin DSL and Java 17**. We will:

1. Apply the Java plugin to obtain the `java` extension, `sourceSets`, and `compileJava`.
2. Use the `java { }` accessor to set the toolchain.
3. Use the `sourceSets.named("main")` container to add a Java source directory.
4. Configure a task typed as `JavaCompile`.
5. Register a typed `Copy` task and establish a dependency using `TaskProvider`.
6. Create a typed extension `LessonOptions` and a typed task `PrintHeadline` using `Property<String>`.

Input file tree:

```text
typed-api-demo/
├── settings.gradle.kts
├── build.gradle.kts
├── docs/
│   └── guide.txt
├── src/
│   ├── main/java/demo/Main.java
│   └── extra/java/demo/Helper.java
└── build/                     (generated by Gradle after running)
```

**File `settings.gradle.kts`:**

```kotlin
rootProject.name = "typed-api-demo"
```

**File `build.gradle.kts`:**

```kotlin
import org.gradle.api.DefaultTask
import org.gradle.api.provider.Property
import org.gradle.api.tasks.Copy
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.TaskAction
import org.gradle.api.tasks.compile.JavaCompile

plugins {
    java
}

// Custom extension registered by the build script.
abstract class LessonOptions {
    abstract val headline: Property<String>
}

// Custom task with input declared via typed API.
abstract class PrintHeadline : DefaultTask() {
    @get:Input
    abstract val headline: Property<String>

    @TaskAction
    fun printHeadline() {
        println("[LESSON] " + headline.get())
    }
}

val lessonOptions =
    extensions.create("lessonOptions", LessonOptions::class.java)

lessonOptions.headline.convention("Kotlin DSL typed API")

// Auto-generated accessor from the Java plugin.
java {
    toolchain.languageVersion.set(JavaLanguageVersion.of(17))
}

// SourceSetContainer: add Java source outside src/main/java.
sourceSets {
    named("main") {
        java.srcDir("src/extra/java")
    }
}

// TaskContainer: configure task provided by the Java plugin.
tasks.named<JavaCompile>("compileJava") {
    options.encoding = "UTF-8"
}

// Register Copy task and keep its provider rather than forcing Task realization.
val stageDocs = tasks.register<Copy>("stageDocs") {
    group = "learning"
    description = "Put guide.txt into build/staged-docs"
    from(layout.projectDirectory.file("docs/guide.txt"))
    into(layout.buildDirectory.dir("staged-docs"))
}

// New task depending on stageDocs's provider.
tasks.register("prepareStudy") {
    group = "learning"
    dependsOn(stageDocs)
    doLast {
        println("[STAGE] docs ready")
    }
}

// Custom task receiving value from extension via Property<T>.
tasks.register<PrintHeadline>("printHeadline") {
    group = "learning"
    headline.set(lessonOptions.headline)
}
```

**File `docs/guide.txt`:**

```text
A small guide for Gradle Kotlin DSL.
```

**File `src/extra/java/demo/Helper.java`:**

```java
package demo;

public final class Helper {
    private Helper() {
    }

    public static String message() {
        return "typed Gradle API";
    }
}
```

**File `src/main/java/demo/Main.java`:**

```java
package demo;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println("Hello from " + Helper.message());
    }
}
```

**Environment preparation:** Have a suitable JDK 17 and a Gradle version supporting Java 17; use the project's Gradle Wrapper if available. For a new directory without a Wrapper, install a compatible Gradle version and run `gradle wrapper` once to create `gradlew`/`gradlew.bat` and `gradle/wrapper`. If no JDK satisfies the toolchain, install one or configure provisioning first. The example needs no external dependencies since it only uses the Java plugin and standard library.

On Linux/macOS run each command inside the project directory:

```bash
./gradlew -q printHeadline
./gradlew -q prepareStudy
./gradlew -q compileJava
java -cp build/classes/java/main demo.Main
```

On Windows PowerShell:

```powershell
.\gradlew.bat -q printHeadline
.\gradlew.bat -q prepareStudy
.\gradlew.bat -q compileJava
java -cp build\classes\java\main demo.Main
```

**Expected result of each command** when run successfully, listed separately so they do not depend on independent task ordering:

- `printHeadline` prints `[LESSON] Kotlin DSL typed API`.
- `prepareStudy` prints `[STAGE] docs ready`, while task `stageDocs` has copied `guide.txt` into `build/staged-docs/guide.txt`.
- `compileJava` with `-q` normally prints no lines from `Main` because it only compiles without running `main`.
- `java -cp ... demo.Main` prints `Hello from typed Gradle API`.

Outputs worth checking:

```text
build/
├── classes/java/main/demo/
│   ├── Main.class
│   └── Helper.class
└── staged-docs/
    └── guide.txt
```

Even though `Helper.java` sits in `src/extra/java`, it is still compiled because we added the directory via `sourceSets.named("main")`. If you remove the `java.srcDir("src/extra/java")` configuration and run `./gradlew clean compileJava`, the compiler will fail to find the `Helper` class needed by `Main`; this verifies the role of the source-set container.

**Why does this example properly demonstrate typed APIs?**

| Element | Configuration Line | Type Used |
| --- | --- | --- |
| Java extension | `java { ... }` | `JavaPluginExtension` via accessor |
| Source set container | `sourceSets.named("main")` | `SourceSetContainer` / `SourceSet` |
| Existing task | `tasks.named<JavaCompile>("compileJava")` | `TaskProvider<JavaCompile>` |
| New task | `tasks.register<Copy>("stageDocs")` | `TaskProvider<Copy>` |
| Task dependency | `dependsOn(stageDocs)` | Task provider reference |
| Custom extension | `extensions.create("lessonOptions", LessonOptions::class.java)` | `LessonOptions` |
| Custom task | `tasks.register<PrintHeadline>(...)` | `PrintHeadline` |
| Task input | `headline.set(lessonOptions.headline)` | `Property<String>`, preserving data relationship |

The `PrintHeadline` class uses `@get:Input` on the Kotlin property so Gradle knows this is a task input, and `@TaskAction` on the execution method. The task only prints to the console and declares no file outputs, so this example demonstrates types and execution timing; do not expect it to have output files for Gradle to skip via up-to-date checks. For real file-generating tasks, also declare `@OutputFile` or `@OutputDirectory` appropriately and keep the work deterministic.

## 9. Accessing Typed Elements in Plugins or Shared Build Logic

A simple build script can use short accessors like `java { ... }`. Inside plugin logic, convention plugins, or functions reused across projects, you often must specify the model and type explicitly:

```kotlin
import org.gradle.api.Project
import org.gradle.api.plugins.JavaPluginExtension
import org.gradle.api.tasks.compile.JavaCompile

fun configureJava(project: Project) {
    project.pluginManager.apply("java")

    project.extensions.configure(
        JavaPluginExtension::class.java
    ) {
        toolchain.languageVersion.set(JavaLanguageVersion.of(17))
    }

    project.tasks.named("compileJava", JavaCompile::class.java) {
        options.encoding = "UTF-8"
    }
}
```

This is an **illustrative function**, not a complete standalone plugin file: it must be placed in appropriate Gradle code and invoked with a `Project`. It shows that the core Gradle API also has overloads taking an explicit `Class<T>`; the `named<T>` and `configure<T>` syntax in `build.gradle.kts` are Kotlin DSL conveniences for shorter calls.

When a plugin may only appear later, you can register configuration to run at the time the plugin is applied instead of looking it up upfront:

```kotlin
import org.gradle.api.plugins.JavaPluginExtension

pluginManager.withPlugin("java") {
    extensions.configure<JavaPluginExtension> {
        toolchain.languageVersion.set(JavaLanguageVersion.of(17))
    }
}
```

This snippet is suitable for build logic running on a project; when the Java plugin is present, the configuration block is applied. It avoids `getByType` errors when the extension does not yet exist at configuration execution time.

Do not mechanically put all task configuration or realization inside `afterEvaluate`. For most normal rules, `plugins.withId`/`pluginManager.withPlugin` combined with `tasks.named`, `tasks.withType().configureEach`, and providers is enough to express the proper timing.

## 10. Common Errors When Converting from Groovy DSL to Kotlin DSL

| Error/Symptom | Cause | Resolution |
| --- | --- | --- |
| `Unresolved reference: java` when writing `java { ... }` | Java plugin was not declared in `plugins` at accessor generation time or wrong receiver scope | Declare `plugins { java }` if suitable, or `extensions.configure<JavaPluginExtension> { ... }` after applying the plugin |
| `Unresolved reference: useJUnitPlatform` | Block is configuring a generic `Task`, not type `Test` | Use `tasks.named<Test>("test") { useJUnitPlatform() }` |
| `Unresolved reference: from`/`into` | Task was registered as generic `Task` instead of `Copy` | Use `tasks.register<Copy>("name") { ... }` |
| `compileJava` task not found | Project has not applied Java plugin, wrong project, or wrong task name | Verify plugin/project path, check `./gradlew tasks --all` |
| `getByType<JavaPluginExtension>()` fails | Requested extension has not been registered yet | Apply plugin first, or wait with `withPlugin` |
| Assuming `"main"` string is checked at compile time | `named("main")` still looks up by name at configuration time | Verify exact element name and use available accessors where appropriate |
| Task does not run despite `tasks.register` | Registration does not mean execution request | Run the task by name or declare a dependency from an executed target |
| Slow configuration due to repeated `get()` calls | Forcing task realization or provider evaluation prematurely | Use `named`, `register`, `configureEach`, and pass providers |
| Generated file is not properly consumed by downstream task | Only wrote string path without declaring input/output relationship | Wire output providers and declare task inputs/outputs |
| Creating new extension then calling `myExtension { }` in the same script fails in Kotlin | Extension was created after the accessor generation phase | Keep the object returned by `extensions.create` or use typed APIs |
| Accessing `sourceSets` not recognized by IDE | No plugin declaring container or build logic environment lacks accessors | Use Java plugin and explicit `SourceSetContainer` when needed |
| Trying to translate Groovy syntax directly | Kotlin differs in strings, function calls, and properties | Use `"..."`, `.set(...)`, `register<T>`, and Kotlin lambdas |

A common conversion:

```groovy
// Groovy DSL (build.gradle)
tasks.named('compileJava') {
    options.encoding = 'UTF-8'
}
```

```kotlin
// Kotlin DSL (build.gradle.kts)
tasks.named<JavaCompile>("compileJava") {
    options.encoding = "UTF-8"
}
```

In Kotlin DSL, specify `JavaCompile` when specialized APIs are needed. If code runs in a build script where Gradle types lack implicit imports, add the import for `JavaCompile` so Kotlin compiles. The difference is not just quote marks: choosing the right types and provider APIs makes scripts easier to check and maintain.

## 11. A Safe Workflow for Reading and Editing Configurations

When you need to modify an unfamiliar Gradle Kotlin DSL script, follow this path:

1. **Identify applied plugins.** Do not assume `java`, `sourceSets`, or the `test` task exist in every project.
2. **Classify the object.** Is it a task (`JavaCompile`/`Copy`), an extension (`JavaPluginExtension`), or a container (`SourceSetContainer`/`ConfigurationContainer`)?
3. **Choose the matching accessor/API.** Use `java { }` if the accessor exists; use `extensions.configure<T>` if it must be explicit; use `tasks.named<T>`/`register<T>` for tasks.
4. **Keep lazy references.** Prefer `TaskProvider<T>`, `Property<T>`, `Provider<T>`; do not rush to call `get()`.
5. **Verify the right task and timing.** `named` requires the name to already exist; `withPlugin` helps if the plugin is optional/not yet applied; `configureEach` targets a whole set of matching tasks.
6. **Verify with Gradle.** Run `help`, `tasks --all`, specific tasks, or `--dry-run` to inspect the plan, then run for real and inspect expected outputs.

Useful commands in the Section 8 example:

```bash
./gradlew help
./gradlew tasks --all
./gradlew stageDocs --dry-run
./gradlew printHeadline
./gradlew compileJava
```

`--dry-run` shows tasks scheduled to be processed without running task actions; it does not confirm output files were created. To verify actual work, drop `--dry-run` and check `build/staged-docs/guide.txt` or `build/classes/java/main/demo/Helper.class`.

If Kotlin reports compilation errors in `build.gradle.kts`, fix API names/imports/types before investigating task actions; in that situation Gradle has not yet reached executing the corresponding work.

## 12. Hands-On Exercises and Self-Check Questions

**Exercise A — A typed task.** In the Section 8 project, replace `tasks.named<JavaCompile>("compileJava")` with `tasks.withType<JavaCompile>().configureEach` while keeping the `options.encoding` configuration. Explain why this change can also affect the test compilation task if the project adds a `test` source set.

**Exercise B — Accessor vs. explicit API.** Replace the `java { ... }` block with `extensions.configure<JavaPluginExtension> { ... }` in the same project, add the appropriate import, and re-run `compileJava`. Verify the result while still using JDK 17. Do not leave two blocks setting conflicting toolchains.

**Exercise C — Named container.** Rename the source root `src/extra/java` to `src/shared/java`, move `Helper.java`, and update `sourceSets.named("main")`. Run `clean compileJava`. If you forget to update the source set, what error appears and why?

**Exercise D — Custom extension and task.** Change `lessonOptions.headline.convention("Kotlin DSL typed API")` to another string. Run `printHeadline` and predict the output. Then use `headline.set("...")` on the task to override the value received from the extension; explain the difference between a default (`convention`) and an explicitly set value.

**Exercise E — Choosing APIs by scenario.** Given an existing `test` task, a new `Copy` task, a Java extension, and an existing `main` source set, choose among `named<T>`, `register<T>`, `extensions.configure<T>`, and `sourceSets.named`. Explain why `tasks.create`/`getByName` are not the default choices.

**Self-check questions:**

1. How does `TaskProvider<Copy>` differ from an already-realized `Copy` object?
2. Why is `tasks.named<Test>("test")` more useful than `tasks.named("test")` when needing to call `useJUnitPlatform()`?
3. How are `java { }` and `extensions.configure<JavaPluginExtension> { }` related?
4. How does `sourceSets.named("main")` differ from `tasks.named("compileJava")` in terms of element type?
5. At which point in Kotlin DSL are auto-generated accessors based on the model?
6. When an extension is created inside the main body of `build.gradle.kts`, which access pattern depends less on auto-generated accessors?
7. How does `configureEach` help with configuration avoidance?
8. Is a misspelled string name guaranteed to be caught by the Kotlin compiler before Gradle runs?
9. How do `Property<T>` and `Provider<T>` help coordinate between extensions and tasks?
10. When one task must consume a file generated by another task, what kinds of relationships need to be described?

**Takeaway:** In Kotlin DSL, **the object's type determines which APIs can be called**, while **containers and providers determine how objects are located and configured while preserving laziness**. Use auto-generated accessors when plugins publish the model early enough; use `tasks.named<T>`, `tasks.register<T>`, `extensions.configure<T>`, and `sourceSets.named` when explicit operations are needed. Finally, verify with Gradle commands and real outputs to ensure the configuration behaves as intended.
