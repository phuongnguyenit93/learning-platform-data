# Lazy Task Registration and Wiring Extensions to Task Inputs in a Gradle Plugin

## 1. The plugin developer's problem

When a Java project needs custom build capabilities — generating resources, producing template config files, packaging metadata, running check suites, generating reports, or standardizing compiler options — the initial approach is often writing a task in `build.gradle.kts`. When multiple projects must share the same behavior, that logic should be packaged into a **Gradle plugin**.

A good plugin does more than register a task. It must answer three questions:

1. **When does Gradle need to create/configure the task?** If a project only runs `help`, the plugin should not open files, resolve configurations, or create unrelated outputs.
2. **Where do users configure the plugin?** Values such as application name, message, output path, or tool version should belong to a **typed extension** instead of being hardcoded.
3. **How do values flow from the extension into the task?** `Property<T>`, `Provider<T>`, and `RegularFileProperty` are needed to preserve lazy evaluation, input/output tracking, and Configuration Cache compatibility.

The right model:

~~~text
plugins { id("org.example.greeting") }
                 |
                 v
          GreetingPlugin.apply(Project)
                 |
                 +--> create extension "greeting"
                 |       |
                 |       +--> prefix: Property<String>
                 |       +--> recipient: Property<String>
                 |       +--> outputFile: RegularFileProperty
                 |
                 +--> tasks.register("generateGreeting", GenerateGreetingTask)
                 |       |
                 |       +--> @Input prefix <- extension.prefix
                 |       +--> @Input recipient <- extension.recipient
                 |       +--> @OutputFile outputFile <- extension.outputFile
                 |
                 +--> tasks.register("printGreeting", PrintGreetingTask)
                         |
                         +--> @InputFile <- generateGreeting.outputFile
                                  |
                                  +--> Gradle infers dependency on producer
~~~

This is **data flow**. The consumer task needs the producer's output; Gradle can automatically schedule the producer beforehand. The plugin neither has to read extension values early nor run the generator inside `apply`.

**Expected outcome:** running `./gradlew -q printGreeting` on the Java 17 example below prints `Greeting file: Hello, Ada!`, automatically generating `build/generated/greetings/greeting.txt`. Users can change `greeting.recipient`, and Gradle updates the task's input without modifying plugin code.

## 2. Distinguishing task registration, configuration, and execution

Gradle has three conceptual phases: initialization, configuration, and execution. When a plugin is applied during the configuration phase, `apply(Project)` normally runs to **register the build model**. It **should not execute task work**.

| Action | Appropriate phase | Example |
| --- | --- | --- |
| Create extension | Configuration | `extensions.create("greeting", ...)` |
| Declare default values | Configuration, via lazy property | `recipient.convention("Gradle")` |
| Register task | Configuration with lazy API | `tasks.register("generateGreeting", ...)` |
| Wire extension to task properties | Lazy task configuration action | `task.getRecipient().set(extension.getRecipient())` |
| Wire producer output to consumer input | Lazy task configuration | `consumer.getInputFile().set(generator.flatMap(...))` |
| Actual file read/write | Task execution | Method annotated with `@TaskAction` |
| Read concrete input property | When task needs to execute | `getRecipient().get()` inside `@TaskAction` |
| Up-to-date check | Gradle task execution engine | `@Input` + `@OutputFile` |
| Store/reuse task graph | Configuration Cache when enabled & compatible | `--configuration-cache` |

### 2.1. register vs. create

**Prefer:**

~~~kotlin
val taskProvider = tasks.register("hello")
~~~

`register` returns a `TaskProvider`; Gradle only needs to realize/configure the task when there is a reason, such as the task being selected into the graph or accessed by another API. Not every registered task is configured immediately.

**Avoid when unnecessary:**

~~~kotlin
val task = tasks.create("hello")
~~~

`create` eagerly creates and configures the task at the call site. In builds with hundreds of modules and many plugins, uninvoked tasks still add configuration overhead. Do not assume `./gradlew help` must instantiate every task of every plugin.

### 2.2. Do not use task graph ordering in place of data flow

A plugin with a file-writing producer and file-reading consumer must model the relationship via **outputs and inputs**. Writing only `consumer.mustRunAfter(generator)` does **not automatically add generator to the graph** if it is not already requested by another dependency. When the consumer receives a `Provider<RegularFile>` from the producer's output, Gradle receives both the data and the task that produces it.

## 3. What roles do TaskProvider, Property, and Provider play?

| API | Kind | Characteristics |
| --- | --- | --- |
| `TaskProvider<T>` | Reference to a task | Task may not be realized yet; supports `configure`, `map`, `flatMap` |
| `Property<T>` | Mutable lazy property | `set(T)`, `set(Provider<T>)`, `convention(...)` |
| `Provider<T>` | Read-only value provider | `map`/`flatMap`/`zip` and `get` only when truly needed |
| `RegularFileProperty` | Lazy file property | Holds file path and producer metadata |
| `DirectoryProperty` | Lazy directory property | Typed output/input directory |
| `ListProperty<T>` | Lazy list property | Reusable lists, supports `add`/`addAll` |
| `MapProperty<K,V>` | Lazy map property | Typed key-value configuration |
| `ConfigurableFileCollection` | File collection | Classpaths, multiple inputs, built-by provenance |
| `ProviderFactory` | Factory for value sources | `gradleProperty`, `environmentVariable`, `systemProperty`, `provider` |
| `ProjectLayout` | Directory/file layout | `layout.buildDirectory.file(...)` |

**`Property<T>` is a mutable provider**: users can `set` it, plugins can set a `convention`, and tasks can accept a provider of the property. `Provider<T>` lets consumers read the value later without mutating it directly. Avoid calling `get()` early just to copy into a String.

### 3.1. Why is a plain String not enough?

Poor style:

~~~java
String name = extension.getRecipient().get();
task.getRecipient().set(name);
~~~

If executed during `apply`/task configuration, the expression **locks in the value prematurely**. Users may define `greeting { recipient.set("Ada") }` after the plugin is applied; the code above can read the default before the build script finishes configuring. It also flattens a provider relationship into a plain String, obscuring input provenance.

Better:

~~~java
task.getRecipient().set(extension.getRecipient());
~~~

This line does not read the current value; it **links the two properties**. When the task runs, it receives the user-configured value. Gradle can track the input via `@Input`.

### 3.2. Prefer typed properties

An output file should not be configured via an arbitrary String with manual path concatenation, e.g., `project.getBuildDir() + "/..."`. Use `RegularFileProperty` wired to `ProjectLayout` to preserve build-directory relocation and provenance.

## 4. Plugin design: extension is configuration, task is behavior

A small design has three parts:

1. **GreetingExtension**: where users declare `prefix`, `recipient`, and `outputFile`.
2. **GenerateGreetingTask**: task with `@Input`/`@OutputFile`; performs file creation in `@TaskAction`.
3. **GreetingPlugin**: invoked by Gradle upon plugin application; creates the extension, sets conventions, registers tasks, and wires properties.

Adding a consumer task **PrintGreetingTask** illustrates wiring a producer's output file as a consumer's input file without manual `dependsOn`.

**Clear separation:**

- An extension **is not a task**. Users configure `greeting { ... }`; it contains no work action.
- A task **should not query `Project` or the extension container** inside `@TaskAction`. All required data must live in annotated task properties.
- Plugin `apply` **must not create files** or launch external processes. It only sets up the build model.
- A task can carry its own defaults, though in this example defaults live on the extension so users have a single consistent DSL.

## 5. Complete Java 17+ demo structure

We use an **included build `build-logic`** to develop a binary plugin written in Java; the root build is the consuming project. This layout gives build logic a clean boundary. No publishing to the Plugin Portal is needed to run the demo.

~~~text
lazy-plugin-demo/
├── settings.gradle.kts
├── build.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
├── src/
│   └── main/
│       └── java/
│           └── demo/
│               └── GreetingReader.java
└── build-logic/
    ├── settings.gradle.kts
    ├── build.gradle.kts
    └── src/
        ├── main/
        │   └── java/
        │       └── org/
        │           └── example/
        │               └── gradle/
        │                   ├── GreetingExtension.java
        │                   ├── GenerateGreetingTask.java
        │                   ├── PrintGreetingTask.java
        │                   └── GreetingPlugin.java
        └── test/
            └── java/
                └── org/
                    └── example/
                        └── gradle/
                            └── GreetingPluginFunctionalTest.java
~~~

The `src/test` files are added in the TestKit testing section; to run the main tasks first, creating the test file is not yet mandatory. A **real Gradle Wrapper** generated by a Gradle version compatible with Java 17 and `java-gradle-plugin` is required—you cannot just create an empty script named `gradlew`.

### 5.1. Gradle/JDK version selection

The example uses Java language level 17 and public Gradle APIs such as `Plugin<Project>`, `TaskProvider`, `Property`, `RegularFileProperty`, `DefaultTask`, and `@TaskAction`. Use a current Gradle Wrapper compatible with JDK 17 and these APIs. Gradle 9.x requires the JVM running Gradle to match the compatibility matrix; do not assume merely "having JDK 17" makes every plugin in an old build compatible.

Plugin code can be **compiled with Gradle's Java 17 toolchain**, yet because it uses the Gradle API, you **cannot compile the entire plugin using standalone `javac` without the Gradle API on the classpath**. Section 14 provides a Java 17 program that reads the output file so you can test with pure-JDK `javac`/`java`.

## 6. Root settings.gradle.kts: registering the plugin build

**File `settings.gradle.kts`:**

~~~kotlin
pluginManagement {
    includeBuild("build-logic")
}

rootProject.name = "lazy-plugin-demo"
~~~

`pluginManagement.includeBuild` brings the plugin build into **plugin resolution** early enough for root `plugins { id("org.example.greeting") }`. It differs from `include(":build-logic")`: the latter turns the directory into a root subproject and **does not automatically register plugin markers/implementations via the same mechanism**.

In the demo, the plugin is local so no external plugin repository is needed. If a real project uses plugins published from the plugin portal or an internal registry, declare `pluginManagement.repositories` accordingly in root settings. Included `build-logic` still keeps its own settings.

## 7. Included build-logic/settings.gradle.kts

**File `build-logic/settings.gradle.kts`:**

~~~kotlin
rootProject.name = "greeting-build-logic"
~~~

This is a separate Gradle build, not a Java application module. It holds plugin implementations/tests and can be built by Gradle whenever root needs to resolve the local plugin.

Do not place `includeBuild("build-logic")` inside `build-logic`'s own settings; doing so creates recursion/cycles. Nor is root `gradle/libs.versions.toml` automatically shared with included builds; if a catalog is needed, declare/import it intentionally in `build-logic`'s settings.

## 8. Included build-logic/build.gradle.kts

**File `build-logic/build.gradle.kts`:**

~~~kotlin
plugins {
    `java-gradle-plugin`
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

gradlePlugin {
    plugins {
        create("greetingPlugin") {
            id = "org.example.greeting"
            implementationClass = "org.example.gradle.GreetingPlugin"
        }
    }
}
~~~

`java-gradle-plugin`:

- Applies the Java support needed to compile the plugin implementation.
- Supplies the Gradle API dependency required by Java plugin classes.
- Supports declaring the plugin ID and implementation class.
- Generates plugin descriptors so Gradle resolves the plugin by ID, avoiding manual `META-INF/gradle-plugins/...properties` files in the demo.
- Integrates plugin testing/TestKit tooling when configured.

`gradlePlugin.plugins.create("greetingPlugin")` is an **internal identifier inside the build logic DSL**; users apply the **plugin ID** `org.example.greeting`, not the name `greetingPlugin`.

**No third-party runtime dependencies** are needed for the demo plugin, so no Maven repository is required to compile the main classes. When adding JUnit later to test the plugin, `build-logic` will need `repositories { mavenCentral() }` or an approved mirror.

## 9. GreetingExtension.java: managed extension with typed properties

**File `build-logic/src/main/java/org/example/gradle/GreetingExtension.java`:**

~~~java
package org.example.gradle;

import org.gradle.api.file.RegularFileProperty;
import org.gradle.api.provider.Property;

public interface GreetingExtension {
    Property<String> getPrefix();

    Property<String> getRecipient();

    RegularFileProperty getOutputFile();
}
~~~

This is a **Gradle-managed extension interface**. When `project.getExtensions().create("greeting", GreetingExtension.class)` is called, Gradle creates a suitable implementation for the managed getters. Do not write `String` fields and boilerplate setters yourself just to get a typed DSL.

Notably, the interface has no constructor and never instantiates `Property` with `new`. Gradle supplies implementations for getters belonging to the managed properties model. Users can write Kotlin DSL:

~~~kotlin
greeting {
    prefix.set("Hello")
    recipient.set("Ada")
    outputFile.set(layout.buildDirectory.file("generated/greetings/greeting.txt"))
}
~~~

This is a configuration snippet **in the root consumer `build.gradle.kts`**, after the plugin is applied. Values are wired to task inputs via providers rather than read eagerly.

### 9.1. Does an extension need @Input?

**No.** Input/output annotations apply to **tasks Gradle executes**. The extension is where users configure values. The task is where `@Input`, `@InputFile`, and `@OutputFile` enable Gradle to perform up-to-date checks and caching.

Extensions may have conventions/validation; however, if a task reads the extension directly during the execution phase, Gradle does not automatically treat that as a valid task input. You must wire the extension property into an annotated task property.

## 10. GenerateGreetingTask.java: file-generating task with an I/O contract

**File `build-logic/src/main/java/org/example/gradle/GenerateGreetingTask.java`:**

~~~java
package org.example.gradle;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import org.gradle.api.DefaultTask;
import org.gradle.api.file.RegularFileProperty;
import org.gradle.api.provider.Property;
import org.gradle.api.tasks.CacheableTask;
import org.gradle.api.tasks.Input;
import org.gradle.api.tasks.OutputFile;
import org.gradle.api.tasks.TaskAction;

@CacheableTask
public abstract class GenerateGreetingTask extends DefaultTask {
    @Input
    public abstract Property<String> getPrefix();

    @Input
    public abstract Property<String> getRecipient();

    @OutputFile
    public abstract RegularFileProperty getOutputFile();

    @TaskAction
    public void generate() throws IOException {
        String text = getPrefix().get()
                + ", " + getRecipient().get() + "!\n";

        Path output = getOutputFile().get().getAsFile().toPath();
        Files.createDirectories(output.getParent());
        Files.writeString(output, text, StandardCharsets.UTF_8);
    }
}
~~~

This is a **complete Java task type**, compiled inside the plugin build. No task instance exists until the plugin registers it. Gradle automatically generates managed implementations for abstract getters on the task class.

Detailed breakdown:

- `extends DefaultTask`: task belongs to the Gradle model.
- `@Input Property<String> getPrefix()`: prefix value affects file content.
- `@Input Property<String> getRecipient()`: recipient name also affects output.
- `@OutputFile RegularFileProperty getOutputFile()`: tells Gradle the exact file created by the task.
- `@TaskAction`: method performing I/O **only when Gradle executes the task**.
- `getPrefix().get()` and `getRecipient().get()` are **inside the task action**, when Gradle has fully configured the properties. This is the right time to read them.
- `Files.createDirectories(...)` creates the parent directory under `build`; no need for the directory to exist during the configuration phase.
- `Files.writeString(..., UTF_8)` writes a deterministic file with an explicit `\n` newline, so output does not depend on system default charset/line separator.
- `@CacheableTask` is appropriate **for this example** because the output is a deterministic function of declared inputs and implementation, reading no clock, random generator, network, or hidden files.

**Very important:** `@CacheableTask` is not magic. If a real generator reads a schema file, template, Git revision, tool version, or environment variable, you must declare them as appropriate inputs; otherwise the Build Cache can return stale content.

### 10.1. Why not hardcode the output path in the action?

Wrong:

~~~java
// ANTI-PATTERN: undeclared output and reading Project inside task action.
Path out = getProject().getRootDir().toPath()
        .resolve("generated/message.txt");
~~~

A task action accessing `Project` causes Configuration Cache problems, and an undeclared output file prevents Gradle from accurately tracking task correctness. Use `@OutputFile`/`RegularFileProperty` as shown in the demo.

### 10.2. Why not use a String field?

Wrong:

~~~java
private String recipient = "Gradle";
~~~

with the task action reading this field without `@Input`. Gradle may not notice when the name changes. Use managed `Property<String>` and annotated getters so the value participates in input snapshots.

## 11. PrintGreetingTask.java: task receiving the producer's output

**File `build-logic/src/main/java/org/example/gradle/PrintGreetingTask.java`:**

~~~java
package org.example.gradle;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;

import org.gradle.api.DefaultTask;
import org.gradle.api.file.RegularFileProperty;
import org.gradle.api.tasks.InputFile;
import org.gradle.api.tasks.PathSensitive;
import org.gradle.api.tasks.PathSensitivity;
import org.gradle.api.tasks.TaskAction;

public abstract class PrintGreetingTask extends DefaultTask {
    @InputFile
    @PathSensitive(PathSensitivity.NONE)
    public abstract RegularFileProperty getInputFile();

    @TaskAction
    public void print() throws IOException {
        String content = Files.readString(
                getInputFile().get().getAsFile().toPath(),
                StandardCharsets.UTF_8
        ).stripTrailing();

        getLogger().quiet("Greeting file: " + content);
    }
}
~~~

This is the **consumer task**, with `@InputFile` so Gradle knows which file it reads. `@PathSensitive(PathSensitivity.NONE)` means file contents matter while the file path does not contribute to the fingerprint when the task only reads bytes/text. If logic uses the filename/path to produce output, choose another normalization accordingly.

This task only prints to the log and **declares no output artifact**. Therefore do not attach `@CacheableTask`: printing in a previous run cannot be treated as an output file remaining on disk. When this task runs, its print action typically executes every time, while the producer may be `UP-TO-DATE`/`FROM-CACHE`.

**Why use `quiet` logger?** When running `./gradlew -q printGreeting`, the QUIET log level still displays the key line from the action. With `logger.lifecycle`, `-q` normally hides that line. Do not abuse printing for sensitive data; this task only prints a sample greeting.

## 12. GreetingPlugin.java: registering two tasks with register and wiring properties

**File `build-logic/src/main/java/org/example/gradle/GreetingPlugin.java`:**

~~~java
package org.example.gradle;

import org.gradle.api.Plugin;
import org.gradle.api.Project;
import org.gradle.api.tasks.TaskProvider;

public final class GreetingPlugin implements Plugin<Project> {
    @Override
    public void apply(Project project) {
        GreetingExtension greeting = project.getExtensions()
                .create("greeting", GreetingExtension.class);

        greeting.getPrefix().convention("Hello");
        greeting.getRecipient().convention(
                project.getProviders()
                        .gradleProperty("greetingRecipient")
                        .orElse("Gradle")
        );
        greeting.getOutputFile().convention(
                project.getLayout().getBuildDirectory()
                        .file("generated/greetings/greeting.txt")
        );

        TaskProvider<GenerateGreetingTask> generator =
                project.getTasks().register(
                        "generateGreeting",
                        GenerateGreetingTask.class,
                        task -> {
                            task.setGroup("greeting");
                            task.setDescription(
                                    "Generate a greeting text file"
                            );

                            task.getPrefix().set(
                                    greeting.getPrefix()
                            );
                            task.getRecipient().set(
                                    greeting.getRecipient()
                            );
                            task.getOutputFile().set(
                                    greeting.getOutputFile()
                            );
                        }
                );

        project.getTasks().register(
                "printGreeting",
                PrintGreetingTask.class,
                task -> {
                    task.setGroup("greeting");
                    task.setDescription(
                            "Print the text produced by generateGreeting"
                    );

                    task.getInputFile().set(
                            generator.flatMap(
                                    GenerateGreetingTask::getOutputFile
                            )
                    );
                }
        );
    }
}
~~~

This is the core of the lesson. Step-by-step analysis:

1. `project.getExtensions().create("greeting", ...)` adds the user-configurable DSL extension.
2. `convention("Hello")` sets the default prefix; `convention(gradleProperty(...).orElse("Gradle"))` reads the project property **lazily** if the user does not set another value.
3. `outputFile.convention(layout.buildDirectory.file(...))` selects the output file under the build directory as a Provider.
4. `tasks.register(..., GenerateGreetingTask.class, task -> ...)` registers the generator without forcing immediate task creation/execution.
5. `task.getPrefix().set(greeting.getPrefix())` preserves the provider chain from extension to annotated task input; same principle for `recipient` and `outputFile`.
6. `TaskProvider<GenerateGreetingTask> generator` is a handle that does not yet force realization of the producer.
7. `tasks.register("printGreeting", ...)` registers the consumer lazily.
8. `generator.flatMap(GenerateGreetingTask::getOutputFile)` obtains the output provider from the producer task without calling `generator.get()`.
9. `consumer.getInputFile().set(outputProvider)` passes **both the file value and producer metadata** into the consumer's input; Gradle infers the producer–consumer relationship.
10. **No `get()` on extension values inside `apply`** and no file reads inside the task registration action.

**Task graph built when requesting `printGreeting`:**

~~~text
extension.greeting.prefix --------+
                                  +--> generateGreeting @Input
extension.greeting.recipient -----+                 |
extension.greeting.outputFile --> @OutputFile       |
                                                  v
                                          greeting.txt
                                                  |
                                                  v
                                   printGreeting @InputFile
                                                  |
                                                  v
                                        logger.quiet(...)
~~~

When invoking `generateGreeting`, only the producer must run. When invoking `printGreeting`, the consumer implicitly depends on the producer because its input is wired from the output provider. When invoking `help`, no task action runs just because the plugin was applied.

## 13. Root build.gradle.kts: user configures the extension

**File `build.gradle.kts` in root `lazy-plugin-demo`:**

~~~kotlin
plugins {
    id("org.example.greeting")
}

greeting {
    prefix.set("Hello")
    recipient.set("Ada")
}
~~~

**No manual task declarations needed.** The plugin creates `generateGreeting` and `printGreeting`. Nor does the root consumer need to apply `java` just to run the plugin's file-generating/reading tasks.

`prefix.set("Hello")` matches the default to help learners see the mechanism clearly. `recipient.set("Ada")` **overrides the convention** that otherwise reads `-PgreetingRecipient` or defaults to `Gradle`. Once the user explicitly sets `recipient`, `-PgreetingRecipient=X` does not override this explicit configuration.

### 13.1. Changing the output path via the extension

To write output elsewhere, add to the same block:

~~~kotlin
greeting {
    prefix.set("Hello")
    recipient.set("Ada")
    outputFile.set(
        layout.buildDirectory.file("generated/custom/hello.txt")
    )
}
~~~

This is an **alternative option**, not a second block to paste alongside the first. Both `generateGreeting` and `printGreeting` will automatically receive the new path through the provider chain. No Java plugin class edits needed.

### 13.2. Changing prefix

~~~kotlin
greeting {
    prefix.set("Xin chào")
    recipient.set("Lan")
}
~~~

If this alternative snippet is chosen, the output file becomes:

~~~text
Xin chào, Lan!
~~~

and `printGreeting` prints `Greeting file: Xin chào, Lan!`. There is no network, locale, or randomness in the algorithm, so the result is deterministic from the values.

## 14. Running the demo and verifying results with Java 17+

### 14.1. Running tasks via the Gradle Wrapper

Linux/macOS:

~~~bash
./gradlew -q printGreeting
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat -q printGreeting
~~~

**Line from the task action:**

~~~text
Greeting file: Hello, Ada!
~~~

When the build succeeds, the expected file is created at:

~~~text
build/generated/greetings/greeting.txt
~~~

**Exact file content, including trailing newline:**

~~~text
Hello, Ada!
~~~

The `text` block above displays one line of content; the implementation appends a newline character `\n`. Environment-dependent JVM/Gradle warnings may appear despite `-q`; the line above is the key output from the plugin.

### 14.2. Checking the producer directly

~~~bash
./gradlew generateGreeting --console=plain
~~~

This command requests only the producer, without the `printGreeting` consumer. If inputs/outputs remain unchanged on the next run, Gradle can mark `generateGreeting` as `UP-TO-DATE` or `FROM-CACHE` depending on Build Cache configuration.

### 14.3. Java helper reading the generated output

Because **plugin** code uses the Gradle API, if you want a pure-JDK `javac`/`java` command to verify the file, create the following helper.

**File `src/main/java/demo/GreetingReader.java` in the consumer root:**

~~~java
package demo;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public final class GreetingReader {
    private GreetingReader() {
    }

    public static void main(String[] args) throws IOException {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: GreetingReader <file-path>"
            );
        }

        String text = Files.readString(
                Path.of(args[0]), StandardCharsets.UTF_8
        );
        System.out.print(text);
    }
}
~~~

This helper requires no Gradle API. First generate the file with `generateGreeting`, then compile/run Java:

Linux/macOS:

~~~bash
./gradlew generateGreeting
mkdir -p out
javac --release 17 -encoding UTF-8 \
    -d out src/main/java/demo/GreetingReader.java
java -cp out demo.GreetingReader build/generated/greetings/greeting.txt
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat generateGreeting
New-Item -ItemType Directory -Force out | Out-Null
javac --release 17 -encoding UTF-8 -d out src\main\java\demo\GreetingReader.java
java -cp out demo.GreetingReader build\generated\greetings\greeting.txt
~~~

**Exact stdout of the Java helper with default consumer config `Ada`:**

~~~text
Hello, Ada!
~~~

This is a **standalone Java 17 program** reading the file generated by the plugin; it is not the Java implementation of the plugin and registers no Gradle task. `out/` created by `javac` is local output, distinct from `build/generated` managed by the Gradle task.

### 14.4. Why not run javac directly on the plugin code?

The Java classes `GreetingPlugin`, `GenerateGreetingTask`, and `GreetingExtension` import `org.gradle.api.*`. Running `javac` without the Gradle API on the classpath fails with `package org.gradle.api does not exist`. The right workflow for the plugin is `./gradlew :build-logic:build` or building the root that applies the plugin, letting `java-gradle-plugin` provide the Gradle API classpath. Use plain `javac` for the helper without confusing the two kinds of source code.

## 15. Analyzing the lazy chain over time

Four key moments:

**T1 — Gradle begins configuration:** the plugin is applied; the extension and task registrations are declared.

**T2 — User build script configures:**

~~~kotlin
greeting {
    recipient.set("Ada")
}
~~~

At this moment `GenerateGreetingTask` may still be unrealized. The extension property records the new value.

**T3 — Gradle builds the task graph:** for `printGreeting`, Gradle needs to resolve task inputs/dependencies; `generator.flatMap(...)` carries provenance to the producer output. The generator is scheduled before the consumer.

**T4 — Task execution:** Gradle snapshots declared inputs/outputs, evaluates up-to-date/cache status, and invokes `@TaskAction` when needed. The producer calls `recipient.get()` now and writes the file. The consumer reads the existing output file.

Another diagram:

~~~text
Project configuration
  |-- create extension + defaults
  |-- register GenerateGreetingTask (lazy)
  |-- register PrintGreetingTask (lazy)
  |-- user sets greeting.recipient = "Ada"
  |
  v
Task graph for printGreeting
  |-- infer producer task from output provider
  |-- get @Input and @OutputFile metadata
  |
  v
Task execution
  |-- generateGreeting writes greeting.txt when necessary
  |-- printGreeting reads greeting.txt
~~~

**Do not misunderstand:** lazy registration **does not mean** Gradle never configures the task. It means the task is realized/configured only when needed for the requested graph or when another API accesses it. If another plugin uses eager collection APIs, the task can still be realized early.

## 16. convention, set, map, and flatMap

### 16.1. convention is the default; set is the explicitly chosen value

~~~java
greeting.getRecipient().convention("Gradle");
~~~

If the user does not set a value, it will be `Gradle`.

~~~kotlin
greeting {
    recipient.set("Ada")
}
~~~

`set` chooses a new value. An extension property can also accept a `Provider<String>` instead of a hard-coded String:

~~~kotlin
greeting {
    recipient.set(
        providers.gradleProperty("recipientName").orElse("Ada")
    )
}
~~~

Then `./gradlew -PrecipientName=Lan printGreeting` produces expected output `Hello, Lan!`. This is an **alternative configuration** for the root block in section 13; if an explicit `recipient.set("Ada")` remains after it, the last explicit value wins. When multiple plugins/scripts configure tasks, agree on who owns `set`.

### 16.2. map: transforming a value without forcing immediate evaluation

~~~kotlin
val upperRecipient: Provider<String> =
    greeting.recipient.map { it.uppercase() }
~~~

This is an optional snippet in `build.gradle.kts` with typed accessors. It creates a new Provider, evaluated only when a consumer requests it. To pass it to a task property:

~~~kotlin
tasks.named("generateGreeting", org.example.gradle.GenerateGreetingTask::class.java) {
    recipient.set(upperRecipient)
}
~~~

**Warning:** with a Java plugin inside an included build, referencing implementation class `org.example.gradle.GenerateGreetingTask` directly from consumer Kotlin DSL may require appropriate classpath/API design. This is a **conceptual snippet**; to keep the plugin API stable, users should configure the extension rather than depending on public task implementation classes. The basic example does not need this block.

### 16.3. flatMap: obtaining a provider from a provider of an object

Inside the plugin:

~~~java
generator.flatMap(GenerateGreetingTask::getOutputFile)
~~~

`generator` is `TaskProvider<GenerateGreetingTask>`. The method reference returns a `RegularFileProperty`, which is itself a file Provider. `flatMap` flattens the two levels of laziness into `Provider<RegularFile>` while preserving the metadata of the task that produces the output.

Using `generator.map(task -> task.getOutputFile().get())` forces evaluating the file inside the lambda when the provider is queried and loses some benefits of provenance/provider composition. Prefer `flatMap` when the callback returns a Provider.

### 16.4. zip: combining two providers

If a task API expects a single combined string, you can use:

~~~kotlin
val combined: Provider<String> =
    greeting.prefix.zip(greeting.recipient) { prefix, recipient ->
        prefix + ", " + recipient + "!"
    }
~~~

This is a **standalone conceptual snippet**, not a replacement for the demo producer's two `@Input` properties. If `combined` is used as a task input, annotate that input property appropriately; avoid dropping original inputs that affect the result.

### 16.5. orElse and optional inputs

`providers.gradleProperty("greetingRecipient").orElse("Gradle")` gives a default when the CLI/file property is absent. For a required input, omit `convention` so Gradle reports an error if the task is requested without being configured. Never use `getOrElse("...")` inside `apply` to turn a lazy provider into an eager String.

## 17. Wiring producer output to consumer input instead of hard dependsOn

The standard relationship in the demo:

~~~java
task.getInputFile().set(
    generator.flatMap(GenerateGreetingTask::getOutputFile)
);
~~~

Gradle receives a provider knowing **which producer owns the output file**. Because the consumer input is wired directly to the output provider, the task dependency is inferred automatically. When the output path changes, the consumer automatically gets the new path too.

### 17.1. Anti-pattern: passing only the same path

~~~java
// ANTI-PATTERN: only matches path string, carries no producer provenance.
consumer.getInputFile().set(
    project.getLayout().getBuildDirectory()
            .file("generated/greetings/greeting.txt")
);
~~~

Without another task dependency, Gradle is not guaranteed to schedule the generator before the consumer. A build might PASS on a laptop because a stale file happens to exist, yet FAIL on clean CI. Never rely on `mustRunAfter` alone: it does not schedule the generator.

### 17.2. dependsOn still has valid cases

When a consumer has a prerequisite that cannot be expressed via a task output, you can use:

~~~java
task.dependsOn(generator);
~~~

inside the task configuration action. However, if the consumer needs a file, **still model the file via `@InputFile`/`RegularFileProperty`**, not solely via task dependency. Data-driven wiring is clearer and less error-prone than explicit task ordering.

### 17.3. Task-produced directories

When a generator produces **multiple files**, `@OutputDirectory DirectoryProperty` is the right contract. If the Java plugin needs to compile generated Java sources, you can wire the task provider to `SourceDirectorySet.srcDir(TaskProvider)` on the source set. This lets Gradle both recognize the generated source root and infer the producer task.

This is a **conceptual extension**, not part of the `greeting.txt` demo. Do not put generated Java source files into `resources` expecting `compileJava` to compile them automatically.

## 18. Inputs/outputs drive incremental builds and caching

Gradle inspects inputs and outputs to decide whether a task can be skipped or restored from cache. For the producer:

~~~java
@Input Property<String> getPrefix()
@Input Property<String> getRecipient()
@OutputFile RegularFileProperty getOutputFile()
~~~

If `prefix`/`recipient` and the implementation are unchanged and the file still matches, `generateGreeting` can report `UP-TO-DATE`. With Build Cache enabled and a valid cacheable task, Gradle can fetch the output from cache.

### 18.1. Experiment

First run:

~~~bash
./gradlew clean generateGreeting --no-build-cache --console=plain
~~~

**Note:** the demo root only applies the greeting plugin, not Java/Base, so **it does not automatically have a `clean` task**. To run that exact command, apply the `base` plugin on the root build; or simply **omit `clean`** and delete the output file manually in the demo workspace when needed. Commands matching the original demo:

~~~bash
./gradlew generateGreeting --no-build-cache --console=plain
./gradlew generateGreeting --no-build-cache --info --console=plain
~~~

On the next run, the producer can report `UP-TO-DATE` if the file/inputs have not changed. When the user changes `greeting.recipient` from `Ada` to `Lan`, Gradle detects the changed `@Input`; the task must produce new content and the cache key changes.

### 18.2. Do not attach cache annotations to every task

`PrintGreetingTask` only logs to the console and produces no output file. Thus **do not put `@CacheableTask`** on this consumer. The producer creates a file with deterministic content and declared inputs, so caching makes sense there.

If a real generator reads `src/main/schema/api.yaml`, it must also declare `@InputFile` and path normalization. If it invokes an external code generator, the classpath/tool version and non-file arguments can be inputs. Missing any input risks a corrupted cache hit.

### 18.3. Do not let multiple tasks write to the same output file

If two different tasks write to `build/generated/greetings/greeting.txt`, Gradle encounters overlapping outputs; up-to-date/cache checks and parallel execution can break. Each generated file/directory needs a single task owner or clear pipeline staging.

### 18.4. Build Cache vs. Configuration Cache

- Build Cache manages **task outputs**; depends on declared inputs/implementation.
- Configuration Cache manages **configuration/task graph**; depends on configuration inputs and task state serializability.
- Dependency cache manages artifacts/metadata from repositories.

A build can hit the Configuration Cache while the producer task still reruns due to a changed input. Or a task can be `UP-TO-DATE` while the Configuration Cache misses because a setting changed. Never use one cache type to prove the other works.

## 19. Configuration Cache: task actions work only with their own task properties

This is a decisive criterion of plugin quality.

**Correct in the demo:**

~~~java
@TaskAction
public void generate() throws IOException {
    String text = getPrefix().get()
            + ", " + getRecipient().get() + "!\n";
    Path path = getOutputFile().get().getAsFile().toPath();
    Files.createDirectories(path.getParent());
    Files.writeString(path, text, StandardCharsets.UTF_8);
}
~~~

The task action uses only the task's own properties and the Java filesystem API.

**Avoid:**

~~~java
@TaskAction
public void generate() {
    // AVOID: execution-time Project/Extension access.
    Object recipient = getProject().getExtensions()
            .getByName("greeting");
}
~~~

Beyond reading the wrong type, fetching Project/extensions at execution time breaks Configuration Cache compatibility and hides which extension values are real `@Input`s. **Do not call `getProject()` inside a task action** to look up DSL extensions; wire properties during plugin configuration.

### 19.1. Testing Configuration Cache

~~~bash
./gradlew printGreeting --configuration-cache --console=plain
./gradlew printGreeting --configuration-cache --console=plain
~~~

On the first run Gradle can store configuration state; on the second run it can reuse it if inputs are unchanged and the environment is compatible. The console prints cache messages; do not expect a rigid log string since Gradle versions/machines vary.

Gradle may also report other plugins in a project that do not support the Configuration Cache; that does not mean the demo plugin itself is broken. Inspect the Configuration Cache report to pinpoint the actual task/type and reason.

### 19.2. Do not capture Project inside task action closures

Groovy/Kotlin anti-pattern example:

~~~kotlin
tasks.register("badTask") {
    doLast {
        println(project.name)
    }
}
~~~

`project` is accessed during the execution phase. Under the Configuration Cache, this triggers errors or deprecated behavior depending on the Gradle version. If a task genuinely needs to print the project name, declare a typed `@Input Property<String>`, set `project.name` during task configuration, and have the task action read that property.

### 19.3. External environment inputs

When a plugin needs an environment variable:

~~~java
task.getRecipient().set(
    project.getProviders()
        .environmentVariable("GREETING_RECIPIENT")
        .orElse("Gradle")
);
~~~

This is an **optional snippet** to replace recipient wiring. It keeps the provider lazy, tying input changes to the task. Do not call `System.getenv("GREETING_RECIPIENT")` and copy it eagerly if you want to minimize configuration invalidation; nor use environment variables to accidentally leak secrets into a task's output or logs.

## 20. Task configuration avoidance in plugin code

Beyond `register`, key APIs include:

- `tasks.named("taskName", Type.class)`: gets a `TaskProvider` for an already-registered task.
- `TaskProvider.configure(action)`: adds lazy configuration.
- `tasks.withType(SomeTask.class).configureEach(action)`: configures a task type without eagerly realizing every task.
- `project.getPluginManager().withPlugin("java", callback)`: runs configuration when the other plugin is/becomes applied, independent of apply order.
- `Provider.map(...)` and `flatMap(...)`: transform/chain data without calling `get()` early.
- `ProjectLayout.getBuildDirectory()`: lazy output layout instead of hardcoded paths.
- `Property.convention(...)`: default overridable by users.

Avoid eager APIs when unnecessary:

- `tasks.create(...)`;
- `tasks.getByName(...)`;
- `tasks.withType(...).all(...)` when it realizes all existing tasks;
- `TaskProvider.get()` inside `apply`;
- `configuration.resolve()` or `files(...)` iterated early;
- `afterEvaluate(...)` as the default way to read extension values.

### 20.1. withPlugin is better than afterEvaluate for plugin-order integration

When your plugin wants to configure `JavaCompile` only **if the Java plugin is present**, prefer the plugin lifecycle callback:

~~~java
project.getPluginManager().withPlugin("java", applied -> {
    project.getTasks()
            .withType(org.gradle.api.tasks.compile.JavaCompile.class)
            .configureEach(task -> {
                task.getOptions().setEncoding("UTF-8");
            });
});
~~~

This is an **extension snippet** and is not needed for the greeting plugin demo. `withPlugin` handles both cases—whether the Java plugin was applied beforehand or is applied later. Do not apply the Java plugin indiscriminately just to register a custom greeting text task.

### 20.2. afterEvaluate is not required to get final extension values

Poor style:

~~~java
project.afterEvaluate(p -> {
    String name = greeting.getRecipient().get();
    // Do something with name...
});
~~~

Using `afterEvaluate` creates callback-order dependencies, makes plugin composition unpredictable, and triggers unnecessary configuration reads. With managed properties, write:

~~~java
task.getRecipient().set(greeting.getRecipient());
~~~

and let the task engine resolve inputs when needed. Genuinely needing `afterEvaluate` for legacy APIs is a justified exception, not the default.

### 20.3. Do not use eager task queries to "verify the plugin registered"

A plugin should not call `project.getTasks().getByName("generateGreeting")` right after `register` just to verify the task exists. `TaskProvider` is already the returned handle; if registration fails, Gradle throws an appropriate exception. Realizing the task as a "check" defeats lazy configuration.

## 21. Groovy DSL consumer equivalent

If root uses `build.gradle` instead of `build.gradle.kts`, a consumer block looks like:

~~~groovy
plugins {
    id 'org.example.greeting'
}

greeting {
    prefix.set('Hello')
    recipient.set('Ada')
}
~~~

This is **alternative Groovy DSL syntax**, still backed by the Java 17 plugin implementation in `build-logic`. `Property.set(...)` works in Groovy because the extension exposes Gradle `Property` objects. Some build scripts support dynamic property assignment syntax, yet `set(...)` shows beginners the property API clearly.

**Do not** copy Groovy `id '...'` into Kotlin DSL. In Kotlin, use `id("org.example.greeting")` and `recipient.set("Ada")`.

### 21.1. Kotlin plugin implementation follows the same principles

If the plugin is written in Kotlin:

~~~kotlin
abstract class GenerateGreetingTask : DefaultTask() {
    @get:Input
    abstract val recipient: Property<String>

    @get:OutputFile
    abstract val outputFile: RegularFileProperty

    @TaskAction
    fun generate() {
        val text = "Hello, " + recipient.get() + "!\n"
        outputFile.get().asFile.apply {
            parentFile.mkdirs()
            writeText(text, Charsets.UTF_8)
        }
    }
}
~~~

**This is a standalone Kotlin task type snippet, not part of the Java plugin demo**; it requires Gradle API imports and the Kotlin Gradle Plugin Development classpath. The syntactic difference is `@get:Input` on Kotlin property getters, whereas Java uses `@Input` on getter methods.

The principles remain identical: typed managed properties, `tasks.register`, task actions reading only their own properties, and provider wiring.

## 22. Distinguishing extension properties and task properties when debugging

A common mistake: the user sets `greeting.recipient = "Ada"`, yet output remains `Gradle`.

Check in order:

1. Did the plugin apply with the right ID `org.example.greeting`?
2. Is the extension name exactly `greeting`?
3. Did another build script overwrite `recipient.set(...)` afterward?
4. Did the plugin use `task.getRecipient().set(greeting.getRecipient())` or call `get()` prematurely?
5. Is the task being run truly `generateGreeting`/`printGreeting` from this plugin?
6. Was the default set via `convention` or locked with `set` preventing user override?
7. Does the actual output file match the path the consumer reads?
8. Does the producer task declare `@Input` on `recipient`?
9. Does the plugin task action read `task.getRecipient()` or read a different field/extension?
10. Is there a stale output file from an old build, or is Gradle reading from a different workspace?
11. If overriding via `-P`, does root still have an explicit `recipient.set("Ada")`?
12. Do Configuration Cache/Build Cache reports explain why the task was skipped/cached?

**Do not start debugging by disabling all caches.** Caches merely expose broken input modeling; once the contract is fixed, Gradle reruns tasks whenever inputs change.

## 23. Testing the plugin with Gradle TestKit

A plugin may work in one sample project yet fail when applied to a real project, when output paths change, or under the Configuration Cache. **Gradle TestKit** creates a temporary test project and runs Gradle like a real consumer.

### 23.1. Adding dependencies to build-logic

Add to **`build-logic/build.gradle.kts`** (keeping the existing `plugins/java/gradlePlugin` blocks):

~~~kotlin
repositories {
    mavenCentral()
}

dependencies {
    testImplementation(gradleTestKit())
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.test {
    useJUnitPlatform()
}
~~~

This is an **additive snippet**, not a full replacement build script. Gradle's `java-gradle-plugin` wires metadata so `GradleRunner.withPluginClasspath()` puts the plugin under test into the test build. `junit-jupiter:5.11.4` is pinned for the demo; do not assume it is the latest version today.

### 23.2. Java 17 functional test

**File `build-logic/src/test/java/org/example/gradle/GreetingPluginFunctionalTest.java`:**

~~~java
package org.example.gradle;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import org.gradle.testkit.runner.BuildResult;
import org.gradle.testkit.runner.GradleRunner;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class GreetingPluginFunctionalTest {
    @TempDir
    Path projectDir;

    @Test
    void connectsExtensionToTaskAndRunsConsumer() throws Exception {
        Files.writeString(
                projectDir.resolve("settings.gradle.kts"),
                "rootProject.name = \"test-consumer\"\n",
                StandardCharsets.UTF_8
        );

        Files.writeString(
                projectDir.resolve("build.gradle.kts"),
                "plugins { id(\"org.example.greeting\") }\n"
                        + "greeting { recipient.set(\"Ada\") }\n",
                StandardCharsets.UTF_8
        );

        BuildResult result = GradleRunner.create()
                .withProjectDir(projectDir.toFile())
                .withPluginClasspath()
                .withArguments(
                        "printGreeting",
                        "--stacktrace",
                        "--console=plain"
                )
                .build();

        assertTrue(
                result.getOutput().contains(
                        "Greeting file: Hello, Ada!"
                )
        );

        Path generated = projectDir.resolve(
                "build/generated/greetings/greeting.txt"
        );

        assertEquals(
                "Hello, Ada!\n",
                Files.readString(
                        generated,
                        StandardCharsets.UTF_8
                )
        );
    }
}
~~~

**This is a complete functional test** for the demo plugin (once the earlier files exist). It checks both console output and the generated file. If the generator were not scheduled via the consumer's output provider, a clean temporary directory would catch the bug.

Run:

~~~bash
./gradlew :build-logic:test --console=plain
~~~

Depending on how the included build is declared in `pluginManagement` and the Gradle version, the CLI task path may be `:build-logic:test` or another included build identity. An unambiguous way is entering the `build-logic` folder and running Gradle there using a compatible Wrapper:

~~~bash
cd build-logic
../gradlew test --console=plain
~~~

If test dependencies fail to resolve, check repositories in **`build-logic`**, not just the root app. Do not assume root `repositories { ... }` propagates to included builds.

### 23.3. Testing extension and output path changes

You can add separate tests to verify:

- User sets `recipient.set("Lan")` → file becomes `Hello, Lan!\n`.
- User sets `outputFile.set(layout.buildDirectory.file("custom/hello.txt"))` → both producer and consumer use the new path.
- Without customization → default output is `Hello, Gradle!\n`.
- Running `printGreeting` in a clean temp project automatically invokes the producer.
- Running the producer twice consecutively can be `UP-TO-DATE`.
- Task action does not read `Project` and is compatible with `--configuration-cache`.
- User `-PgreetingRecipient=...` only takes effect when extension `recipient` is not explicitly overridden.
- Task names/extension name do not collide with other plugins.

For outputs involving credentials or sensitive data, never print raw secrets in TestKit logs. The demo uses only a public greeting.

## 24. Inspecting lazy behavior and the task graph

Several useful commands:

~~~bash
./gradlew help --console=plain
./gradlew tasks --group greeting --console=plain
./gradlew printGreeting --dry-run --console=plain
./gradlew generateGreeting --info --console=plain
./gradlew printGreeting --configuration-cache --console=plain
~~~

**Explanation:**

- `help`: must not create files merely because the plugin was applied.
- `tasks --group greeting`: lists the two tasks registered by the plugin; task discovery may realize tasks depending on Gradle/version/plugin interactions, so do not use it as absolute proof of how many tasks were configured.
- `printGreeting --dry-run`: shows the planned producer and consumer (usually marked SKIPPED); **creates no output file**.
- `generateGreeting --info`: inspects why a task was UP-TO-DATE/rerun; be cautious with logs if secrets exist.
- `--configuration-cache`: tests storing/reusing the task graph and reveals diagnostics if errors occur.
- `--rerun-tasks`: forces Gradle to re-execute tasks, not a fix for broken input/output wiring.

### 24.1. Diagnosing prematurely realized tasks

If applying the plugin slows down every command, look for:

- `tasks.create` or `tasks.getByName` inside `apply`.
- Overly broad `tasks.all { ... }` or `withType(...).all`.
- `TaskProvider.get()` during configuration.
- `files(...).getFiles()` causing premature input snapshotting/resolution.
- `Configuration.resolve()` during configuration.
- `provider.get()` or `outputFile.get()` before the user sets a value.
- Listeners/`afterEvaluate` registered to read extensions.
- Plugin applying too many heavyweight plugins to every project.

Use Build Scans/Profiler when measuring in practice; do not judge a plugin solely by the task count printed by `tasks`.

## 25. When an extension supplies an input file instead of a String

A real code generator may read a template/schema and write outputs. In that case the extension might expose:

~~~java
public interface CodegenExtension {
    RegularFileProperty getSchemaFile();
    DirectoryProperty getOutputDirectory();
}
~~~

**This is an illustrative interface snippet**, requiring `RegularFileProperty` and `DirectoryProperty` imports and a separate task type performing code generation. The task should have:

~~~java
@InputFile
@PathSensitive(PathSensitivity.RELATIVE)
public abstract RegularFileProperty getSchemaFile();

@OutputDirectory
public abstract DirectoryProperty getOutputDirectory();
~~~

When the plugin registers the task:

~~~java
task.getSchemaFile().set(extension.getSchemaFile());
task.getOutputDirectory().set(extension.getOutputDirectory());
~~~

Gradle tracks the schema file and output directory per contract. For a single input file where only contents matter, `PathSensitivity.NONE` can also fit; choose `RELATIVE` when the relative path participates in output semantics. If the schema changes, the task properly re-runs.

### 25.1. When the task needs a classpath

If the generator runs external Java tools, model the tool classpath with `@Classpath ConfigurableFileCollection` or an appropriate API; executable/tool versions can also affect output. Do not declare only schema and output and then invoke an external program whose version changes go untracked.

### 25.2. Generated Java sources and SourceSet

If a generator creates `.java` files, output normally lives under:

~~~text
build/generated/sources/<generator>/main
~~~

Wire the task output into `sourceSets.main.java.srcDir(taskProvider)` when the Java plugin is present, instead of adding a raw path String. When a consumer receives a `TaskProvider` with `@OutputDirectory`, Gradle retains producer information so the compile task knows to run the generator first.

**Do not treat generated files in `build/` as developer-managed sources** and never write into `src/main/java` from a task action. Keep one exclusive task owner per directory.

## 26. Safety and policy in plugin development

A plugin is code executed **during the build**, able to touch the filesystem, network, process environment, and credentials. Therefore:

- Apply plugins only from trusted sources/repositories.
- Pin plugin versions, use dependency verification, and enforce governance where appropriate.
- Never run `Exec`, network requests, or file writes directly inside `Plugin.apply`.
- Never let a plugin read secrets unless the task genuinely needs them.
- Never print API keys/passwords to loggers or the console.
- Never place credentials inside generated resources/JARs or cacheable outputs.
- Use `providers.environmentVariable`/Gradle credentials APIs and properly scoped task properties.
- Avoid custom tasks writing/modifying files outside the build directory unless explicitly required.
- Never let multiple producer tasks write to the same output path.
- Never mark tasks depending on clocks/randomness/network without input annotations as `@CacheableTask`.
- Do not run untrusted plugin sources on privileged CI build agents.
- Separate publish/deploy tasks from the `build`/`check` lifecycle when they have external side effects.
- Test the plugin on a sample consumer project with a clean directory and Configuration Cache.

**Security note on Configuration Cache:** task properties may be serialized when saving the task graph; do not treat the cache directory as secure password storage. Use appropriate provider/secret scopes and never log secret values.

## 27. Common troubleshooting table

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `Plugin [id: 'org.example.greeting'] was not found` | Missing `pluginManagement.includeBuild("build-logic")` or wrong descriptor | Check root settings/`gradlePlugin` |
| `ClassNotFoundException: GreetingPlugin` | `implementationClass` mismatches package/class | Check Java file and plugin DSL |
| `Extension with name 'greeting' does not exist` | Plugin not applied or different extension name | Use right plugin ID and `create("greeting", ...)` |
| `Unresolved reference: greeting` in Kotlin DSL | Plugin lacks typed accessor at script compile | Check `plugins` block/plugin resolution |
| `Could not create an instance of GreetingExtension` | Invalid managed property interface | Use typed getters supported by Gradle |
| Task `generateGreeting` does not appear | Plugin did not register it or wrong project | Check `tasks` in the right project |
| Output remains `Gradle` despite setting `Ada` | Plugin read `get()` early or overridden later | Wire provider via `set(extension.property)` |
| Input property has no value | Task missing `set`/`convention` | Set required input/default deliberately |
| File missing when running `printGreeting` | Consumer input path carries no producer dependency | `flatMap` from task output provider |
| `File not found` on clean build | Hardcoded path, generator not scheduled | Use provider provenance, inspect `--dry-run` |
| Gradle reports implicit dependency validation | Consumer task reads another output without declaring dependency | Wire `@InputFile` to `@OutputFile` provider |
| Task always re-runs | Missing `@Input`/`@OutputFile` or output mutated externally | Declare complete inputs/outputs |
| Task `UP-TO-DATE` even though real input changed | Hidden input or reading extension outside contract | Add annotated task property |
| Build Cache returns wrong file | Non-deterministic generator or overlapping outputs | Fix task contracts, check hidden inputs |
| Configuration Cache reports execution-time `Project` access | Task action calls `getProject()` or extension container | Move data into typed task properties |
| `No task 'clean'` | Root applies only greeting plugin, no Base/Java | Call producer directly or apply `base` |
| `javac` reports `package org.gradle.api does not exist` | Compiling plugin source with plain JDK without Gradle API | Use `java-gradle-plugin` in Gradle |
| TestKit cannot resolve JUnit | `build-logic` missing repository | Declare Maven Central/mirror in `build-logic` |
| `-PgreetingRecipient=Lan` has no effect | Root's explicit `recipient.set("Ada")` overrode convention | Adjust consumer wiring or remove explicit `set` |
| Consumer task prints stale file | Two tasks share path or wrong cache/dir | Identify exclusive producer owner/outputs |
| `--dry-run` creates no output | That is dry-run semantics | Run the actual task after inspecting the graph |
| Gradle task group missing | Group not set or task not registered | Set `task.setGroup("greeting")` |
| Task `printGreeting` still runs when generator is `UP-TO-DATE` | Consumer only prints to console with no file output | Expected behavior |
| Test changes output path yet consumer does not follow | Consumer hardcoded path instead of provider | Wire `generator.flatMap(...getOutputFile)` |

### 27.1. Six-step debugging workflow

1. **Plugin resolution:** check `pluginManagement.includeBuild` and the Gradle plugin ID.
2. **Extension:** right name, right property getters, right conventions and explicit values?
3. **Task registration:** does the plugin use `tasks.register` and the right task class?
4. **Property wiring:** does the task input receive a provider from the extension rather than an early String snapshot?
5. **Producer/consumer wiring:** does the consumer input receive a provider from the producer's output?
6. **Execution/caching:** does the task action read only declared task inputs, write to the right file, and does Gradle reporting explain skips/caching?

## 28. Practice exercises with answers

**Q1.** How does `tasks.register` differ from `tasks.create`?  
**Answer:** `register` returns a lazy `TaskProvider`, whereas `create` eagerly creates/configures the task.

**Q2.** Should plugin `apply` write `greeting.txt` immediately when applied?  
**Answer:** no; I/O belongs in `@TaskAction` when the task executes.

**Q3.** The plugin wants users to configure the recipient name; which API do you create?  
**Answer:** a typed extension with `Property<String> getRecipient()`.

**Q4.** The task needs the recipient name; which annotation?  
**Answer:** `@Input` on the task property getter.

**Q5.** The task creates a specific file; which annotation/property?  
**Answer:** `@OutputFile RegularFileProperty`.

**Q6.** Why not `task.getRecipient().set(extension.getRecipient().get())`?  
**Answer:** `get()` evaluates early, drops the provider chain, and can read the default before user configuration.

**Q7.** What is the right wiring line from extension → task?  
**Answer:** `task.getRecipient().set(greeting.getRecipient())`.

**Q8.** Why does `convention("Gradle")` differ from `set("Gradle")`?  
**Answer:** `convention` is a default; an explicit `set` in the consumer can override it.

**Q9.** Root consumer sets `recipient="Ada"`; what does `printGreeting` print?  
**Answer:** `Greeting file: Hello, Ada!`.

**Q10.** Where does the producer create the file by default?  
**Answer:** `build/generated/greetings/greeting.txt`.

**Q11.** Does the file contain a trailing newline?  
**Answer:** yes, the Java generator appends `\n` after `!`.

**Q12.** Change `recipient` to `Lan`; which task must re-run when output is stale?  
**Answer:** `generateGreeting` because `@Input` changed; `printGreeting` reads the new file when requested.

**Q13.** Consumer needs producer's output; which wiring API?  
**Answer:** `generator.flatMap(GenerateGreetingTask::getOutputFile)` passed into `@InputFile`.

**Q14.** Does `mustRunAfter` automatically schedule the generator?  
**Answer:** no; it only constrains ordering when both tasks are already in the graph.

**Q15.** Why shouldn't `PrintGreetingTask` have `@CacheableTask`?  
**Answer:** it only logs to the console and produces no output artifact for caching/skipping to make sense.

**Q16.** Is `@CacheableTask` on the generator reasonable?  
**Answer:** yes for this deterministic example with declared inputs; no if hidden time/network state is involved.

**Q17.** Should a task action call `getProject().getExtensions().getByName("greeting")`?  
**Answer:** no; reading extensions at execution breaks separation/input tracking and Configuration Cache compatibility.

**Q18.** What benefit does calling `TaskProvider.get()` inside plugin `apply` offer?  
**Answer:** usually none; it realizes the task early. Keep `TaskProvider` and use `configure`/`flatMap`.

**Q19.** A plugin should only customize `JavaCompile` when the Java plugin is present; which API fits?  
**Answer:** `pluginManager.withPlugin("java", callback)` and `withType(JavaCompile).configureEach`.

**Q20.** Is `afterEvaluate` needed for the extension's `recipient` to receive its final value?  
**Answer:** no; wire the lazy property provider from extension to task.

**Q21.** Advantage of `layout.buildDirectory.file(...)`?  
**Answer:** lazy file provider that respects build directory relocation.

**Q22.** `-PgreetingRecipient=Lan` does not override `recipient.set("Ada")` in the demo—why?  
**Answer:** the project property is only the convention; the consumer's explicit `set` wins.

**Q23.** To use `-PrecipientName=Lan` as a real input, how do you configure it?  
**Answer:** `recipient.set(providers.gradleProperty("recipientName").orElse("Ada"))` in consumer DSL.

**Q24.** Does `@InputFile` need normalization in the build cache?  
**Answer:** it should have an appropriate `@PathSensitive`; `NONE` if only contents govern behavior, `RELATIVE` when relative paths matter.

**Q25.** A generator produces multiple Java files; what output should it use?  
**Answer:** `@OutputDirectory DirectoryProperty` wired to the source set via task provider.

**Q26.** Can the producer task be `UP-TO-DATE` while the print consumer still executes?  
**Answer:** yes; the consumer has no output file to skip/cache.

**Q27.** Can a Java 17 plugin be compiled directly with `javac` without the Gradle API?  
**Answer:** no; the plugin imports `org.gradle.api.*` and requires the Gradle API classpath.

**Q28.** What does the `javac` command in section 14 verify?  
**Answer:** the Java 17 helper reading the plugin-generated file; it does not compile the plugin implementation.

**Q29.** What is TestKit `withPluginClasspath` for?  
**Answer:** supplying the plugin-under-test to the temporary Gradle test build.

**Q30.** In the demo, to change the output path and have the consumer follow automatically, what must be edited?  
**Answer:** change the extension's `outputFile`, without hardcoding the input path in the Print task.

**Q31.** Does `-q` show `logger.quiet`?  
**Answer:** yes; QUIET level stays visible, unlike many lifecycle logs.

**Q32.** If root applies only the greeting plugin, does `./gradlew clean` always exist?  
**Answer:** no; it requires the Base/Java plugin or a custom `clean` task.

**Q33.** Why is `TaskProvider.flatMap` better than hardcoding the file path?  
**Answer:** preserves lazy values, producer provenance, and implicit task dependencies.

**Q34.** Is `dependsOn(generator)` needed alongside `inputFile.set(generator.flatMap(...))` in the demo?  
**Answer:** no; provider wiring already expresses the data dependency.

**Q35.** When is `@OutputDirectory` needed instead of `@OutputFile`?  
**Answer:** when a task owns a directory containing a set of generated files rather than a single file.

**Q36.** A custom task needs a secret API key: should it write the key into the generated output for easier testing?  
**Answer:** no; use proper secret management and avoid logging/caching secrets unnecessarily.

## 29. Plugin author checklist

- [ ] Plugin only registers the build model inside `apply`, running no I/O or task actions?
- [ ] Uses `tasks.register` instead of eager `create`?
- [ ] Uses `TaskProvider`, `tasks.named`, and `configureEach` when needed?
- [ ] Extension exposes typed `Property`/file properties rather than raw mutable fields?
- [ ] Defaults use `convention`, not overriding explicit user configuration?
- [ ] Tasks have complete `@Input`/`@InputFile`/`@OutputFile`/`@OutputDirectory` annotations?
- [ ] Extension→task is wired with `set(provider)`, never calling `get()` early?
- [ ] Producer→consumer is wired via `flatMap` on the output provider?
- [ ] Does not use `mustRunAfter` to substitute for actual task dependencies?
- [ ] Task actions read only their own annotated task properties?
- [ ] Never calls `getProject()` or the extension container during task execution?
- [ ] Outputs placed under `layout.buildDirectory` with a single task owner?
- [ ] Generator is deterministic before applying `@CacheableTask`?
- [ ] Input file paths use sensible `@PathSensitive` settings?
- [ ] Does not cache console-only/side-effect-only tasks like file producers?
- [ ] Never leaks secrets in outputs, cache, or task logs?
- [ ] Never resolves configurations or traverses files inside plugin `apply`?
- [ ] Integrates with other plugins via `withPlugin`, independent of apply order?
- [ ] Does not abuse `afterEvaluate` to read DSL extensions?
- [ ] Plugin ID/`implementationClass` matches the class file/package?
- [ ] Build logic specifies clear Gradle Wrapper/JDK/Gradle API compatibility?
- [ ] Included `build-logic` has its own settings and plugin resolution?
- [ ] Includes TestKit functional tests in a clean temporary directory?
- [ ] Tests verify both file content and consumer task dependencies?
- [ ] Tested `--configuration-cache` for at least two runs?
- [ ] Verified output changes when extension input changes?
- [ ] Verified consumer follows when extension output path changes?
- [ ] Distinguishes `-P` conventions from explicit user `set`?
- [ ] Docs explain CLI tasks, expected outputs, and failure diagnostics?
- [ ] Plugin scope applies only to needed projects, not forcing every subproject unconditionally?

## 30. Official references

- [Gradle — Binary Plugins](https://docs.gradle.org/current/userguide/implementing_gradle_plugins_binary.html): `Plugin<Project>`, extension, task registration, and `java-gradle-plugin`.
- [Gradle — Writing Plugins](https://docs.gradle.org/current/userguide/writing_plugins.html): plugin development in build logic or standalone plugins.
- [Gradle — Task Configuration Avoidance](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html): `tasks.register`, `TaskProvider`, `tasks.named`, and lazy configuration.
- [Gradle — Configuring Tasks Lazily](https://docs.gradle.org/current/userguide/lazy_configuration.html): property defaults, task registration, and deferred configuration.
- [Gradle — Properties and Providers](https://docs.gradle.org/current/userguide/properties_providers.html): `Property`, `Provider`, `convention`, `map`/`flatMap`/`zip`.
- [Gradle — Implementing Custom Tasks](https://docs.gradle.org/current/userguide/implementing_custom_tasks.html): `DefaultTask`, input/output annotations, managed properties, and `@TaskAction`.
- [Gradle — Best Practices for Tasks](https://docs.gradle.org/current/userguide/best_practices_tasks.html): producer/consumer wiring, lazy outputs, cacheable work, and avoiding eager `get()`.
- [Gradle — Configuration Cache Requirements](https://docs.gradle.org/current/userguide/configuration_cache_requirements.html): avoiding Project/extension reads during task execution, provider-backed inputs.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): task graph caching and compatibility.
- [Gradle — Testing Binary Plugins](https://docs.gradle.org/current/userguide/test_kit.html): GradleRunner, `withPluginClasspath`, and functional testing.
- [Gradle — Best Practices for Structuring Builds](https://docs.gradle.org/current/userguide/best_practices_structuring_builds.html): `build-logic` included builds and plugin ownership.
- [Gradle — Working with Files](https://docs.gradle.org/current/userguide/working_with_files.html): task output providers, file collections, and task dependencies.
- [Gradle — Incremental Builds](https://docs.gradle.org/current/userguide/incremental_build.html): declared inputs/outputs, `UP-TO-DATE`.
- [Gradle — Build Cache](https://docs.gradle.org/current/userguide/build_cache.html): cacheable task outputs and input fingerprints.

**Conclusion:** A well-designed Gradle plugin creates a **typed extension to receive configuration**, **typed tasks with annotated inputs/outputs**, and connects them with **Provider APIs** rather than reading values eagerly. `tasks.register` and `TaskProvider` enable lazy task creation; `extension.property → task.input` preserves final user configuration, while `producer.output → consumer.input` via `flatMap` lets Gradle infer task dependencies automatically. `@TaskAction` performs I/O only when the task runs. Combining `convention`, `Property.set(Provider)`, `RegularFileProperty`, the Configuration Cache, and TestKit makes plugins ergonomic, properly incremental/cacheable, and resilient across multi-module builds.
