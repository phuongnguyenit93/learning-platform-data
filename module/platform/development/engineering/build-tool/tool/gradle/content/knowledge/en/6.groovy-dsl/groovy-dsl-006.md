# Configuring Extensions and Named Objects with Groovy DSL

**Topic:** Gradle Build Tool  
**Knowledge Group:** Groovy DSL

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **extensions**, **extra properties**, **tasks**, **named domain objects**, and **containers managing named objects** in Gradle.
2. Understand why Groovy DSL blocks such as `application { ... }`, `java { ... }`, `sourceSets { ... }`, or `publishing { ... }` appear after applying the appropriate plugin.
3. Configure a built-in extension, retrieve an extension by name/type, and configure a named element using `named(...)`.
4. Choose appropriately among `create(...)`, `register(...)`, `named(...)`, and `configureEach(...)` to avoid creating or configuring objects prematurely.
5. Read and run a working Gradle Groovy DSL project on Java 17+, and understand how plugins declare their own extensions and containers.
6. Diagnose errors such as "Could not find method ...", "Task with name ... not found", wrong object names, misunderstood closure receivers, and overuse of eager operations.

This lesson focuses on **configuring the build model with Groovy DSL**, not on writing applications in Groovy. Snippets in `build.gradle` are Groovy code running in the Gradle context; application code in the hands-on example is Java 17.

## 1. Why Does Gradle Have Extensions and Named Objects?

Gradle organizes configuration using an object model. A plugin can contribute capabilities to a project in the form of:

- **Extension**: an object holding a plugin's options or a meaningful group of settings. For example, the `application` plugin creates the `application` extension to set `mainClass`; the `java` plugin provides the `java` extension for toolchains and Java settings.
- **Task**: a unit of work to be executed, such as `run`, `compileJava`, or `jar`. Each task has **a unique name within its project** and belongs to the `tasks` collection.
- **Named domain object**: a configuration entity identified by name inside a container, such as source sets `main`/`test`, configurations `implementation`/`runtimeClasspath`, publication `mavenJava`, or task `run`.
- **NamedDomainObjectContainer**: an object managing elements of the same type, guaranteeing unique names within the container, and supporting creating, referencing, selecting, and configuring by name.
- **Provider/Property**: APIs representing and wiring configuration values, deferring value reads until needed and modeling task inputs.

Intuitive example:

~~~groovy
plugins {
    id 'application'
}

application {
    mainClass = 'example.Main'
}

tasks.named('run') {
    args 'Lan'
}
~~~

There are two very different operations:

- `application { ... }` configures **an extension** created by the `application` plugin.
- `tasks.named('run') { ... }` finds and configures **an already existing task by name** in the `tasks` container. It does not create a new `run` task.

If you remove the `application` plugin, the `application` extension and `run` task normally do not exist. A DSL block does not invent a feature simply because you write its name in `build.gradle`.

### 1.1. Model Diagram

~~~text
Project (Gradle project)
├── extensions (ExtensionContainer)
│   ├── java             -> JavaPluginExtension
│   ├── application      -> JavaApplication
│   └── lesson           -> custom extension if registered by plugin/script
│       └── channels     -> NamedDomainObjectContainer<ChannelSpec>
│           ├── dev      -> ChannelSpec(name="dev")
│           └── prod     -> ChannelSpec(name="prod")
├── tasks (TaskContainer)
│   ├── run              -> JavaExec
│   ├── compileJava      -> JavaCompile
│   └── jar              -> Jar
└── configurations (ConfigurationContainer)
    ├── implementation
    └── runtimeClasspath
~~~

The diagram illustrates **examples from matching plugins and configurations**, without implying every Gradle project contains all of these extensions/tasks/configurations. Even though all are named, tasks and dependency configurations have different APIs, lifecycles, and meanings.

## 2. How Does Groovy DSL Turn Objects into Configuration Blocks?

A block like:

~~~groovy
application {
    mainClass = 'example.Main'
}
~~~

is a concise way to invoke the configuration API for the `application` extension. The plugin registered an extension object under the name `application`, and Gradle exposed that object in the build script DSL.

In Groovy, curly braces `{ ... }` create a **closure**. Gradle configures the closure so properties and methods inside it can target the object being configured (closure delegate). As a result, `mainClass` inside the `application` block is interpreted as a property on the `application` extension, not a global Java variable.

Correct mental flow:

~~~text
Block name registered by plugin / supported by Gradle
    ↓
Which object is the closure configuring?
    ↓
Do the property and method names exist on that object?
    ↓
Which plugin/task actually consumes the configured value?
~~~

When closures are nested across multiple levels, the receiver also changes. For example, `java.toolchain.languageVersion` is a property on the Java Toolchain Specification, whereas `application.mainClass` belongs to the application extension. Do not assume fields with similar-looking names belong to the same object.

**Common Groovy DSL syntax:**

~~~groovy
application {
    mainClass = 'example.Main'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.register('announce') {
    group = 'help'
    description = 'Print a message'
    doLast {
        println 'Message from task'
    }
}
~~~

Parentheses can be omitted in simple Groovy calls; however, for readability and to avoid confusion with nested closures, this lesson prefers parenthesized syntax on APIs like `named(...)` and `register(...)`.

### 2.1. An Extension Is Not the Same as an Extra Property (`ext`)

Gradle provides **ExtraPropertiesExtension** (commonly accessed via `ext`) to attach arbitrary key–value pairs:

~~~groovy
ext.releaseLabel = 'demo'
~~~

The `releaseLabel` value here is only a dynamic extra property, **not a strongly typed plugin extension** like `application`, `java`, or an extension created by a plugin via `extensions.create(...)`.

Comparison:

| Mechanism | Example | Suitable when |
|---|---|---|
| Typed extension | `application { mainClass = 'example.Main' }` | A plugin provides a stable configuration model |
| Gradle Property/Provider | `providers.gradleProperty('releaseLabel')` | Reading configuration from standard project property sources |
| Extra property (`ext`) | `ext.releaseLabel = 'demo'` | Passing an ad-hoc value in simple build logic |
| Named object | `tasks.named('run') { ... }` | Configuring an existing element inside a named collection |

Do not use `ext` to simulate a complex extension model: keys receive minimal validation and lack clear type/Provider structure. Adding `ext.releaseLabel` also does not cause Gradle to automatically create a corresponding task or plugin.

## 3. Configuring Extensions Provided by Plugins

### 3.1. The `application` Plugin

~~~groovy
plugins {
    id 'application'
}

application {
    mainClass = 'example.Main'
    applicationDefaultJvmArgs = ['-Dapp.mode=lab']
}
~~~

- The `application` plugin provides the `application` extension along with the `run` task and distribution tasks.
- `mainClass` specifies the class containing `public static void main(String[] args)`.
- `applicationDefaultJvmArgs` applies default JVM arguments to execution entry points supported by the plugin; it does not alter the JVM running Gradle itself.
- If the `Main` class is not in the right package/classpath or lacks a valid `main` method, setting `mainClass` cannot fix the code on its own.

### 3.2. The `java` Extension

~~~groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

This configures the Java plugin extension, specifying a Java 17 toolchain for compatible tasks. It is **distinct from** the JDK version running the Gradle daemon; the environment must have a compatible JDK available or have toolchain provisioning configured.

### 3.3. Accessing via API Instead of a DSL Block

An extension can also be retrieved explicitly:

~~~groovy
def javaExtension = extensions.getByName('java')
println javaExtension.class.name
~~~

This snippet is **only an access example** when the `java` plugin is already applied; the `println` runs during the configuration phase if placed directly at the top level of the root `build.gradle`. In type-checked code, prefer `getByType(JavaPluginExtension)` or `configure(type, Action)` when the extension type is known, avoiding scattered string names.

Example accessing the `application` extension:

~~~groovy
def appModel = extensions.getByName('application')
println appModel.mainClass.get()
~~~

The second line prints `example.Main` if the value was previously set. This is the configuration value **of the extension**; do not confuse it with the application's stdout when running the `run` task.

**Order note:** The plugin must be applied before accessing the extension it creates. Block names alone do not tell you which plugin owns an extension if a project defines custom build logic or multiple plugins register DSL blocks.

## 4. Named Objects and Common Manipulation APIs

The `NamedDomainObjectContainer` model lets you work with objects by **identifier name**, such as `main`, `test`, `run`, `jar`, `implementation`. Names are typically case-sensitive.

| API | What does it do? | Relationship to lazy configuration |
|---|---|---|
| `create('dev')` | Immediately creates `dev` in the container | **Eager**: entity is instantiated at call time |
| `register('dev')` | Registers `dev` to be created only when actually needed | **Lazy**: returns a `NamedDomainObjectProvider` |
| `named('dev')` | Retrieves a provider referencing an **existing/registered** object by name | Usually **lazy**; does not create a new name |
| `named('dev') { ... }` | Attaches a configuration action to the object with that name | Preferred when configuring a specific element |
| `getByName('dev')` | Retrieves the object immediately by name | Usually forces the object to be realized |
| `configureEach { ... }` | Applies configuration to objects in the collection as they are configured | Suitable for applying a rule across many objects without eagerly creating them all |
| `withType(T).configureEach { ... }` | Configures objects of type `T` | Commonly used for tasks, e.g., `JavaCompile` |

With `named(...)`, Gradle can fail if the name does not exist in the container. **Do not use `named(...)` as a way to create new objects.** With `create`/`register`, the container must support creating new elements; having a name-taking API does not mean every container type should use `register()` identically from a domain standpoint.

### 4.1. Tasks: Register New, Then Configure by Name

~~~groovy
tasks.register('welcome') {
    group = 'help'
    doLast {
        println 'Welcome from Gradle'
    }
}

tasks.named('welcome') {
    description = 'Print greeting'
}
~~~

- `register('welcome')` provides a `TaskProvider` for the new task without needing immediate realization.
- `named('welcome')` retrieves the provider and adds configuration; it does not create a second task.
- Running `./gradlew -q welcome` prints one line from the action:

~~~text
Welcome from Gradle
~~~

If you replace `named('welcome')` with `named('unknownTask')`, Gradle will fail looking up the name; verify the task is created in the same project and the plugin is applied.

### 4.2. Configuring Existing Tasks by Name/Type

~~~groovy
plugins {
    id 'java'
}

tasks.named('jar', Jar) {
    archiveBaseName = 'sample'
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
}
~~~

- The `java` plugin registers `jar` and `compileJava`; `jar` is of type `Jar`.
- `named('jar', Jar)` both selects by name and checks the expected type.
- `withType(JavaCompile).configureEach` applies UTF-8 encoding to `JavaCompile` tasks configured by Gradle during the build.
- `archiveBaseName` only changes the base portion of the archive name; it does not replace the entire packaging configuration.

When only one task needs changes, use `named('name')`. When a rule applies to **multiple tasks of the same type**, use `withType(...).configureEach`. Avoid `tasks.all { ... }` or direct lookups that unnecessarily realize every task.

### 4.3. Source Sets: The `main` and `test` Objects

~~~groovy
plugins {
    id 'java'
}

sourceSets {
    named('main') {
        java.srcDir('src/shared/java')
    }

    named('test') {
        java.srcDir('src/integrationTestSupport/java')
    }
}
~~~

- The Java plugin provides `sourceSets`, a collection of named `SourceSet`s.
- `main` and `test` are default source sets created by the `java` plugin.
- `named('main')` and `named('test')` configure **existing objects**.
- `java.srcDir(...)` adds a source path; by contrast, assigning `srcDirs` directly can overwrite the existing directory list.
- Adding a source directory does not automatically create Java files inside it. If the directory is empty, tasks have no corresponding sources to process.

### 4.4. Dependency Configurations: Named Objects Different from Tasks

~~~groovy
plugins {
    id 'java'
}

configurations.named('implementation') {
    description = 'Dependencies for main code'
}
~~~

`implementation` is the name of a **dependency configuration** created by the Java plugin. It is not a task. You cannot run `./gradlew implementation` to "execute" a configuration like a task unless another task with the same name is explicitly registered.

Also distinguish **configuring the object**:

~~~groovy
configurations.named('implementation') {
    description = 'Compile dependency scope'
}
~~~

from **declaring a library** in that configuration:

~~~groovy
dependencies {
    implementation 'org.apache.commons:commons-lang3:3.14.0'
}
~~~

The second snippet adds a dependency via `DependencyHandler`, rather than configuring the `description` property of the `Configuration`. When adding an external dependency outside the main example, Gradle needs a suitable repository such as `mavenCentral()` to resolve it.

## 5. Runnable Practice: Java 17, Extensions, and Default Named Objects

This hands-on lab requires no external libraries. It uses the **`application` plugin**, a Java 17 toolchain, the `main` source set, and the named `run` and `jar` tasks. You will see how `build.gradle` settings affect the Java program.

### 5.1. Directory Structure

~~~text
groovy-extension-lab/
├── settings.gradle
├── build.gradle
├── gradlew                   # created in Wrapper step
├── gradlew.bat
├── gradle/wrapper/...
└── src/
    ├── main/java/demo/Main.java
    └── shared/java/demo/Formatter.java
~~~

If the Wrapper is not created yet, initially you only need the two Gradle files and two Java files. You can use an installed Gradle binary to run `gradle wrapper` once, then use the Wrapper and commit the necessary files.

**settings.gradle**

~~~groovy
rootProject.name = 'groovy-extension-lab'
~~~

**build.gradle**

~~~groovy
plugins {
    id 'application'
}

application {
    mainClass = 'demo.Main'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

// sourceSets is an extension/container provided by the java plugin.
sourceSets {
    named('main') {
        java.srcDir('src/shared/java')
    }
}

// Configure the run task registered by the application plugin.
tasks.named('run', JavaExec) {
    args 'Lan'
}

// Configure the jar task registered by the Java plugin.
tasks.named('jar', Jar) {
    archiveBaseName = 'groovy-extension-lab'
}

// Rule applied to Java compilation tasks of this type.
tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
}

// Project-registered task using a project property.
def lessonTitle = providers.gradleProperty('lessonTitle')
    .orElse('Groovy DSL')

tasks.register('showTitle') {
    inputs.property('lessonTitle', lessonTitle)

    doLast {
        println 'Lesson=' + lessonTitle.get()
    }
}
~~~

**src/main/java/demo/Main.java**

~~~java
package demo;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        String name = args.length == 0 ? "Guest" : args[0];
        System.out.println(Formatter.greet(name));
    }
}
~~~

**src/shared/java/demo/Formatter.java**

~~~java
package demo;

public final class Formatter {
    private Formatter() {
    }

    public static String greet(String name) {
        return "Hello, " + name + "!";
    }
}
~~~

**Why does Java compile?** The `Formatter` class lives in `src/shared/java`, which is not a default source root of the Java plugin. The `sourceSets.named('main')` block **appended** that directory to the `main` Java source set. Since both classes share package `demo` and are compiled for `main`, `Main` can call `Formatter.greet(...)`.

### 5.2. Running with the Wrapper

On Linux/macOS:

~~~bash
./gradlew -q run
./gradlew -q showTitle
./gradlew -q showTitle -PlessonTitle="Gradle Practice"
./gradlew jar
~~~

On Windows PowerShell:

~~~powershell
.\gradlew.bat -q run
.\gradlew.bat -q showTitle
.\gradlew.bat -q showTitle -PlessonTitle="Gradle Practice"
.\gradlew.bat jar
~~~

**Output produced by the Java app when running `run`** (omitting JVM/Gradle logs if any):

~~~text
Hello, Lan!
~~~

**Default `showTitle` action output:**

~~~text
Lesson=Groovy DSL
~~~

**`showTitle` action output with `-PlessonTitle`:**

~~~text
Lesson=Gradle Practice
~~~

These strings are program/task outputs, not full Gradle logs. The JAR filename created in `build/libs/` also depends on the project version and corresponding archive rules; do not assume the exact full filename without checking the actual artifact.

### 5.3. Reviewing the Configuration

| `build.gradle` snippet | Object configured | Meaning |
|---|---|---|
| `application { mainClass = ... }` | `application` extension | Specifies the main class when running the app |
| `java { toolchain { ... } }` | Java plugin extension | Provides the Java 17 toolchain |
| `sourceSets.named('main') { ... }` | `SourceSet` named `main` | Adds a source code directory |
| `tasks.named('run', JavaExec) { ... }` | Task named `run` | Passes argument `Lan` to `main` |
| `tasks.named('jar', Jar) { ... }` | Task named `jar` | Sets the archive base name |
| `tasks.withType(JavaCompile).configureEach` | Collection of `JavaCompile` tasks | Sets a shared charset |
| `tasks.register('showTitle')` | New task registered by project | Runs an action printing the lesson label |

Note the two "configuration" points during a build:

- Extension and task configuration closures are registered/applied during the **configuration phase**.
- The `println` inside `showTitle`'s `doLast` runs during the **execution phase** when that task executes.

Do not place network fetches, API calls, or heavy computation at the top level of root `build.gradle` just to configure an extension, because build configuration can run even when that task is not requested.

## 6. Defining Custom Extensions: How Are Extensions Registered?

When **using** a plugin, you usually only write blocks like `application { ... }` or `java { ... }`. When **writing a plugin or building a custom DSL**, you can create extensions and expose them to build scripts.

The example below illustrates the mechanism with a simple managed type. This is **a separate `build.gradle` example**—do not paste it directly into Section 5's `build.gradle`.

**settings.gradle**

~~~groovy
rootProject.name = 'custom-extension-lab'
~~~

**build.gradle**

~~~groovy
plugins {
    id 'base'
}

// Gradle generates an implementation for the managed interface.
interface GreetingOptions {
    org.gradle.api.provider.Property<String> getMessage()
    org.gradle.api.provider.Property<String> getTarget()
}

// Register the extension under the name greeting.
def greetingModel = extensions.create('greeting', GreetingOptions)

greeting {
    message = 'Hello'
    target = 'Gradle'
}

tasks.register('showGreeting') {
    doLast {
        println greetingModel.message.get() + ', ' + greetingModel.target.get() + '!'
    }
}
~~~

Run:

~~~bash
./gradlew -q showGreeting
~~~

Action prints:

~~~text
Hello, Gradle!
~~~

**This is the fundamental extension mechanism:**

1. `GreetingOptions` declares two properties following Gradle's managed type model; you do not manually write fields and constructors for each property.
2. `extensions.create('greeting', GreetingOptions)` registers a project extension under the name `greeting`.
3. The `greeting { ... }` block configures the extension by its registered name, and Groovy DSL assignment syntax sets values on the `Property` objects.
4. The task consumes both values via `get()`. This exercise demonstrates reading values explicitly; production plugins should wire `Property` objects into typed task inputs so Gradle can manage inputs/outputs and support the configuration cache.

**Note on real-world plugin design:** Do not duplicate extension definitions across every `build.gradle` in hundreds of modules. Package the extension type, extension registration, and corresponding tasks into a shared plugin (a plugin class or convention plugin) and let modules consume the DSL. The example above intentionally puts everything in one file to inspect the mechanism.

## 7. Defining a Custom Container Holding Multiple Named Objects

When configuration has **multiple entities of the same kind**—such as `dev`/`staging`/`prod` environments or multiple report groups—a single extension with dozens of fields like `devMessage`, `prodMessage`, `stagingMessage` scales poorly. Instead, an extension can hold a **`NamedDomainObjectContainer<T>`**, where each element has its own `name` and properties.

### 7.1. Managed Object and Named Container Example

The next example is independent of Sections 5 and 6. It demonstrates declaring a type, registering a container, creating two named channels, and then configuring an already registered channel.

**settings.gradle**

~~~groovy
rootProject.name = 'named-container-lab'
~~~

**build.gradle**

~~~groovy
plugins {
    id 'base'
}

// Element with a name and Gradle-managed property.
interface ChannelSpec extends org.gradle.api.Named {
    org.gradle.api.provider.Property<String> getMessage()
}

// Extension containing a container of named ChannelSpec items.
abstract class LessonExtension {
    abstract org.gradle.api.provider.Property<String> getTitle()
    abstract org.gradle.api.NamedDomainObjectContainer<ChannelSpec> getChannels()

    void channels(
        org.gradle.api.Action<? super
            org.gradle.api.NamedDomainObjectContainer<ChannelSpec>> action
    ) {
        action.execute(getChannels())
    }
}

// Install extension under the name lesson.
def lessonModel = extensions.create('lesson', LessonExtension)

lesson {
    title = 'Groovy DSL'

    channels {
        register('dev') {
            message = 'Development mode'
        }
        register('prod') {
            message = 'Production mode'
        }
    }
}

// named() retrieves the already registered object without creating a new one.
lessonModel.channels.named('dev') {
    message = 'Hello from dev'
}

tasks.register('showDev') {
    doLast {
        def channel = lessonModel.channels.named('dev').get()
        println 'lesson=' + lessonModel.title.get()
        println 'channel=' + channel.name
        println 'message=' + channel.message.get()
    }
}
~~~

Run:

~~~bash
./gradlew -q showDev
~~~

Action output:

~~~text
lesson=Groovy DSL
channel=dev
message=Hello from dev
~~~

**Understanding the example:**

- `ChannelSpec` is a named managed object type; the `name` property comes from the `Named` interface, while `message` is each element's own `Property<String>`.
- `LessonExtension` has a `title` property and a `channels` container. Gradle can instantiate managed properties of container types.
- The `channels(Action)` method enables the nested `channels { ... }` DSL block to configure the container.
- `register('dev')` and `register('prod')` **register two names**, each with its own `message` configuration.
- `lessonModel.channels.named('dev') { ... }` **adds configuration** to `dev`; it does not create a new `dev` channel, and the later configuration updates `message` to `"Hello from dev"`.
- `.get()` at the final read forces the `dev` object to be realized. With a large container, avoid calling `get()` early when you can wire providers to consumers instead.
- Task `showDev` accesses the extension inside the action to keep the example short and easy to follow. In production plugins for large projects, use a typed task with `@Input` and `Property`/`Provider` rather than capturing dynamic `Project`/extension objects in task actions if you want optimal configuration cache and incremental build behavior.

Because names live in a container, calling `register('dev')` a second time typically fails with a duplicate name error. If you intend to modify an existing `dev`, use `named('dev')` instead of repeating `create`/`register`.

### 7.2. A Common Shorthand Syntax in DSLs

Many Gradle containers support using the object name directly as a block:

~~~groovy
sourceSets {
    main {
        java.srcDir 'src/shared/java'
    }
}
~~~

This syntax is convenient thanks to Groovy/Gradle DSL, but for long-lived maintainable code—especially when requiring lazy configuration or wanting to **clearly distinguish creation from modification**—explicit syntax is usually clearer:

~~~groovy
sourceSets.named('main') {
    java.srcDir('src/shared/java')
}
~~~

For custom containers, shorthand syntax like `dev { ... }` depends on configuration rules provided by the container; when you want certainty, use `register('dev') { ... }` to create or `named('dev') { ... }` to configure an existing object.

## 8. Key Principles When Using `Provider` and Lazy Configuration

### 8.1. Do Not Confuse a `Provider` with an Extracted Value

Example:

~~~groovy
def label = providers.gradleProperty('lessonLabel')
    .orElse('Default')

tasks.register('showLabel') {
    doLast {
        println label.get()
    }
}
~~~

`label` is a **Provider**; calling `get()` reads the current value according to the Provider model. `TaskProvider` returned by `tasks.register(...)` is a provider for a **task**, while `NamedDomainObjectProvider` returned by `container.register(...)` or `named(...)` references a **named object**. They all support deferral, yet they represent different kinds of values.

For properties declared as Gradle `Property<String>`, you commonly use:

~~~groovy
message.convention('Default')
message.set('New value')
~~~

- `convention(...)` sets a default value that can be overridden by explicit configuration.
- `set(...)` declares the value chosen by the user or build logic itself.
- `get()` reads the value and can fail if the property has no value.
- In environments with multiple configuration sources, combine `Provider` with `map`/`orElse` rather than forcing early value reads.

### 8.2. How Lazy Is Lazy?

| Notation | Typical effect timing | Recommendation |
|---|---|---|
| `tasks.create('report')` | Creates task immediately during configuration | Avoid in new code |
| `tasks.register('report')` | Registers task; realizes only when needed | Preferred |
| `tasks.getByName('report')` | Retrieves task immediately | Only use when the instance is truly needed |
| `tasks.named('report')` | Obtains `TaskProvider` for existing task | Preferred when configuring by name |
| `tasks.withType(Test) { ... }` | May eagerly configure many tasks | Replace with `withType(Test).configureEach` |
| `tasks.withType(Test).configureEach { ... }` | Configures by type as objects are configured | Preferred for general rules |
| `provider.get()` during configuration | Reads value immediately | Only when the value is strictly needed to configure |
| `Provider` wired into task `Property` | Gradle manages the value chain better | Preferred for long-lived plugin/build logic |

Lazy configuration does not mean an object is **never created**: if it is needed to run or supply data, Gradle still realizes it. The benefit is avoiding instantiating and configuring **objects unrelated** to the requested tasks.

### 8.3. Configuration Phase vs. Execution Phase

~~~groovy
println 'Configuring build'

tasks.register('demoPhase') {
    println 'Configuring demoPhase'

    doLast {
        println 'Executing demoPhase'
    }
}
~~~

The first two lines belong to **configuration** code (the line inside `register` depends on when the task is realized); the line inside `doLast` runs **when the task executes**. The frequency and order of configuration log lines can vary when Gradle uses the configuration cache; do not use this example to assert a fixed log ordering across all Gradle versions.

Do not hold `Project` references or read arbitrary environment/network resources inside task actions. For real task types, declare inputs/outputs via `Property`, `RegularFileProperty`, `DirectoryProperty`, `@Input`, `@InputFile`, and appropriate APIs so Gradle knows when to re-run and can support caching.

## 9. Avoiding Scope and Plugin Ordering Mistakes

### 9.1. Configuring an Extension Before the Plugin Exists

Conceptually wrong:

~~~groovy
application {
    mainClass = 'demo.Main'
}

// No application plugin providing the extension in this project.
~~~

Unless another plugin defines an extension named `application`, Gradle will fail with a missing method/property error. Fix by applying the appropriate plugin first:

~~~groovy
plugins {
    id 'application'
}

application {
    mainClass = 'demo.Main'
}
~~~

### 9.2. Named Objects Live Inside a Specific Project

In a multi-project build, `:app:run` and `:service:run` are two tasks belonging to **two projects**; they may share the short name `run`, yet have different paths. Likewise, an extension on project `app` does not automatically appear in `service` simply because the root project or another subproject configured it.

When configuring multiple projects, apply plugins to the right projects and use convention plugins / shared build logic where appropriate. Do not call `extensions.getByName('application')` on root when the plugin is only applied to `:app`.

### 9.3. Difference Between Extensions and Containers

An extension can contain **multiple properties** or a **container** of different objects. However, not every `{ ... }` block is an extension or a `NamedDomainObjectContainer`:

~~~groovy
repositories {
    mavenCentral()
}
~~~

The `repositories` block is the DSL of `RepositoryHandler`, defining where dependencies are fetched. Do not lump every block in `build.gradle` into the same category. When unsure, check the exact API type in the Gradle DSL reference or plugin documentation.

## 10. Common Errors and Diagnostics

### Error 1: `Could not find method application() for arguments ...`

**Symptom:** Gradle does not recognize the `application { ... }` block.

**Check:** Was the `application` plugin applied to the **right project**? Does the block name match the extension registered by the plugin? Did an earlier configuration error occur in the build script?

**Fix:** Apply the plugin or use the exact extension name from the documentation. Do not blindly replace it with `ext.application`, which is a different mechanism.

### Error 2: `Task with name 'run' not found`

**Symptom:** `tasks.named('run')` cannot find it.

**Check:** Did the `application` plugin create `run`? Are you configuring the root project or a subproject? Is the task really named lowercase `run`?

**Fix:** Target the right project and apply the plugin. If you need a **new** task, use `tasks.register('taskName')`, not `named` to create one.

### Error 3: `Cannot create ... as it already exists`

**Symptom:** Calling `create('dev')` or `register('dev')` repeatedly with a name that already exists.

**Fix:** To modify an existing object, use `named('dev') { ... }`. If you truly need a second object, choose a different meaningful name.

### Error 4: `No such property` / `Could not set unknown property`

**Symptom:** Setting a property that does not exist on an extension or targeting the wrong closure receiver.

**Check:** Which type is the object being configured? Is the property named `mainClass` or `mainClassName`? What syntax does the documentation for your plugin/Gradle version show? Does a `Property<T>` require `set(...)` or support Groovy DSL assignment?

**Fix:** Check the type's API, avoid overly deep closure nesting, and qualify names/objects explicitly when needed. Do not guess APIs from examples of different plugins.

### Error 5: `named(...)` Does Not Create New Objects

**Symptom:** Calling `sourceSets.named('integrationTest')` when that source set does not yet exist.

**Fix:** If a new source set is genuinely needed, consider:

~~~groovy
sourceSets {
    create('integrationTest') {
        java.srcDir('src/integrationTest/java')
    }
}
~~~

This only creates the source set and source directory. To **run integration tests** as a standard pipeline, you still need to configure classpaths, a `Test` task, test frameworks, and lifecycle wiring; a new source set does not automatically come with a full testing pipeline.

### Error 6: Slow Task Configuration and Overly Broad Scope

**Symptom:** Unrelated tasks are created/configured and build configuration takes a long time.

**Check:** Are you using `tasks.all`, `getByName`, `withType(Test) { ... }`, or iterating over all tasks? Are you calling `Provider.get()` prematurely?

**Fix:** Prefer `register`, `named`, and `configureEach` scoped strictly to what is needed. Avoid heavy work during the configuration phase.

### Error 7: Extension Has a Value, Yet the Task Does Not Change

**Symptom:** You configure `greeting { message = 'Hello' }`, but the task keeps printing a hardcoded value.

**Root cause:** Extensions only **store configuration**; tasks/plugins must **read and apply** those properties. There is no automatic link from every extension to every task.

**Fix:** Use `Provider`/`Property` to wire the extension into task inputs, or configure the task explicitly. In production plugins, create a custom task type with annotated inputs/outputs so Gradle tracks changes.

## 11. Checklist for Designing Maintainable Groovy DSL

1. **Know who owns the DSL block.** Check the plugin, project, and object type before writing config.
2. **Group meaningful settings into extensions.** When writing plugins, use `Property<T>`/`Provider` so configurations are typed and easy to wire.
3. **Use containers for multiple objects of the same kind.** Each object has a stable `name`; only create new ones when needed.
4. **Match API to action:** `create`/`register` to add new; `named` to configure existing; `configureEach` to apply broad rules.
5. **Avoid eager configuration.** Do not overuse `getByName`, `all`, premature `get()`, or iterating over all tasks during configuration.
6. **Keep extension → task relationships explicit.** Values only take effect when consumed by a task or plugin.
7. **Separate configuration from action.** Declare inputs/outputs and defer actual work to task execution.
8. **Respect project scope.** In multi-project builds, apply plugins and configurations to the right modules.
9. **Follow official APIs.** Plugins define their own extension, object, and property names; verify against the right docs/version.
10. **Verify with a small task.** Use the Wrapper to verify the task is registered, receives the right values, and produces expected output when run.

## 12. Self-Check Exercises

**Question 1.** After applying the `application` plugin, do `application { mainClass = 'demo.Main' }` and `tasks.named('run') { args 'A' }` configure the same object or different objects?

**Question 2.** If you want to create a new `report` task and later update `report`'s `description`, should you use `register(...)` or `named(...)` for each operation?

**Question 3.** In the Java plugin, does `sourceSets.named('main')` create a source set or retrieve an existing one? To add a path without losing default source roots, what should you call?

**Question 4.** Why is `register('prod')` usually better than `create('prod')` when a container supports lazy registration and `prod` is not needed immediately?

**Question 5.** A plugin creates an extension named `lesson` without registering any task that reads `lesson.title`. Does writing `lesson { title = 'Hello' }` automatically rename the JAR?

**Question 6.** A plugin has registered channel `dev`. To update `dev`'s `message`, is calling `register('dev')` again right? What should you use?

**Question 7.** How do `tasks.withType(Test) { ... }` and `tasks.withType(Test).configureEach { ... }` differ regarding task configuration?

**Suggested answers:**

1. Different: `application` is a configuration extension; `run` is a named task.
2. `register('report')` to create the task; `named('report') { description = ... }` to configure the task with that name.
3. Retrieves existing `main`; `java.srcDir('...')` appends a source root.
4. `register` returns a provider, deferring instantiation/configuration until needed and reducing unrelated work.
5. No; the extension must be consumed by a plugin/task to affect behavior or artifacts.
6. No; call `named('dev') { message = ... }` on the existing object.
7. The `configureEach` form is the preferred lazy configuration API; the direct closure form may eagerly configure many tasks.

## Official Documentation for Deeper Study

- [Gradle User Manual — Writing Build Scripts](https://docs.gradle.org/current/userguide/writing_build_scripts_intermediate.html): extensions, plugins, and Gradle configuration blocks.
- [Gradle User Manual — Developing Binary Plugins](https://docs.gradle.org/current/userguide/implementing_gradle_plugins_binary.html): registering extensions and defining custom DSLs.
- [Gradle User Manual — Collections](https://docs.gradle.org/current/userguide/collections.html): named domain objects, collection structures, custom containers.
- [Gradle User Manual — Gradle Managed Types](https://docs.gradle.org/current/userguide/custom_gradle_types.html): managed properties, typed models, and named objects.
- [Gradle User Manual — Task Configuration Avoidance](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html): `register`, `named`, `configureEach`, and avoiding eager configuration.
- [Gradle DSL — NamedDomainObjectContainer](https://docs.gradle.org/current/dsl/org.gradle.api.NamedDomainObjectContainer.html): `create`/`register`/`named`/`getByName` methods.
- [Gradle API — ObjectFactory](https://docs.gradle.org/current/javadoc/org/gradle/api/model/ObjectFactory.html): how Gradle instantiates typed extensions and named containers.

**Takeaway:** Extensions answer **"how is this plugin/project configured?"**; named domain objects answer **"which named element in which collection is being configured?"**. Groovy DSL uses closures to express both concisely; only understanding object ownership, names, types, and lifecycles makes Gradle configuration accurate, efficient, and maintainable.