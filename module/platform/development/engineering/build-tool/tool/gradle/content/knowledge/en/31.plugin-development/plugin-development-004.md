# Designing Typed Extensions with Managed Properties

**Topic:** Build Tool Gradle  
**Knowledge Group:** Plugin Development

## Learning Objectives

After this lesson, you will be able to:

1. Design a **typed plugin extension** for users to configure in the Groovy DSL without relying on maps or dynamic extra properties.
2. Explain the purpose and differences among **Provider<T>**, **Property<T>**, **ListProperty<T>**, **SetProperty<T>**, **MapProperty<K,V>**, **RegularFileProperty**, **DirectoryProperty**, and **ConfigurableFileCollection**.
3. Declare a **Gradle-managed type** using an interface or abstract class with JavaBeans getters like **Property<String> getMessage()**, so Gradle provides the implementation automatically.
4. Create an extension using **project.getExtensions().create(...)**, set defaults with **convention(...)**, and allow user overrides with **set(...)**.
5. Wire an extension to a custom task with **task.getX().set(extension.getX())**, keeping Providers lazy instead of calling **get()** early or using **afterEvaluate**.
6. Model task inputs/outputs with **@Input**, **@InputFile**, **@InputFiles**, **@OutputFile**, **@OutputDirectory**, and related annotations, avoiding misleading Gradle on values/caching.
7. Write a **binary Gradle plugin in Java 17** and provide a runnable Groovy DSL consumer generating a UTF-8 file with deterministic content.
8. Run a small Java 17 program with **javac/java** to verify the exact artifact content produced by the plugin.
9. Test configuration changes via **-P**, choosing among convention, set, Provider.map, finalization, handling optional inputs, and reporting clear errors.
10. Write a **functional test** for the plugin using **Gradle TestKit + JUnit Jupiter**, verifying the plugin ID, typed DSL, task outcome, and output content.
11. Explain the relationship among managed properties, **UP-TO-DATE**, **FROM-CACHE**, and the **Configuration Cache** without conflating these mechanisms.
12. Diagnose common errors: invalid abstract getters, missing values, incorrect file types, `afterEvaluate`/early `get()`, untracked inputs, and `Project` references inside task actions.

**Core Principle:** An extension is the **configuration contract**, a task is the **execution unit**, and a Provider/Property is the **typed, lazy data channel**. The plugin wires extension properties to task properties. Gradle inspects the declared task inputs/outputs to decide whether the task must re-run. Never use an extension to perform I/O or read the Project model inside `@TaskAction`.

## 1. Why do we need typed extensions?

A Gradle plugin often needs users to specify names, toggle features, pass lists, output files, or metadata. An older design might rely on extra properties:

~~~groovy
// Anti-pattern: dynamic configuration, hard to validate and not lazy.
ext.greetingMessage = 'Hello'
ext.greetingEnabled = 'false'
ext.greetingOutput = 'build/greeting.txt'
~~~

These values lack a clear type contract:
- `'false'` is a **String**, not a Boolean.
- The path is a String, carrying no Provider/Gradle layout semantics.
- A misspelled property name may only be caught when the task runs.
- Defaults, validation, documentation, and Provider support must all be hand-rolled.
- If the plugin reads an extra property immediately inside `apply()`, it may read it before the build script finishes configuring.

A typed extension enables:

~~~groovy
greeting {
    message.set('Hello')
    recipient.set('Mai')
    uppercase.set(false)
    tags.set(['gradle', 'java17'])
    metadata.set([kind: 'lesson', level: 'basic'])
    outputFile.set(layout.buildDirectory.file('generated/greeting.txt'))
}
~~~

Here `message` and `recipient` have type `Property<String>`, `uppercase` is `Property<Boolean>`, `tags` is `ListProperty<String>`, `metadata` is `MapProperty<String,String>`, and `outputFile` is `RegularFileProperty`.

**Value of a typed model:** The API is discoverable, testable, accepts Provider values, provides defaults, distinguishes files from directories, and tells Gradle when work must execute.

### 1.1. Three layers of responsibility

~~~text
build.gradle (consumer)
     |
     v
greeting { message.set(...); outputFile.set(...) }
     |
     v
GreetingExtension                    <- CONFIGURATION MODEL
     | Property<String>
     | ListProperty<String>
     | MapProperty<String,String>
     | RegularFileProperty
     |
     | set(Provider), do not call get prematurely
     v
GenerateGreetingTask                 <- EXECUTION MODEL
     | @Input, @OutputFile
     | @TaskAction
     v
build/generated/greeting.txt         <- OUTPUT ARTIFACT
~~~

`Plugin.apply(Project)` only creates the extension, sets conventions, and registers tasks. Real I/O happens in the task action during the execution phase, not when the plugin is applied.

### 1.2. An extension is not a task

| Component | Role | Appropriate action |
|---|---|---|
| **Extension** | Public configuration contract | Expose managed getters |
| **Plugin<Project>** | Model setup and wiring | `extensions.create`, `tasks.register` |
| **Custom task** | Perform work | `@Input`/`@Output`, `@TaskAction` |
| **Provider** | Pass values computable later | `map`, `flatMap`, `set(Provider)` |
| **Build script** | Consumer selects configuration | `message.set(...)`, `outputFile.set(...)` |
| **Gradle task engine** | Decides whether task needs execution | Based on inputs/outputs and cache |

Do not treat having a typed extension as proof that a task automatically becomes cacheable: **the task type must still declare accurate inputs and outputs**.

## 2. How do Provider and Property differ?

### 2.1. Provider<T> — read-only value

`Provider<T>` represents a value that may not be computed yet, such as a Gradle project property:

~~~groovy
def receiverProvider = providers.gradleProperty('recipientName')
        .orElse('Mai')

tasks.register('showReceiver') {
    doLast {
        println receiverProvider.get()
    }
}
~~~

If the invocation passes **-PrecipientName=Lan**, the task prints `Lan`. Without that property, it prints `Mai`.

**Key takeaway:** `Provider.get()` retrieves the value. Inside a task action when the value is ready, that is appropriate. Inside `Plugin.apply()` to fetch a file not yet generated by another task is usually too early.

### 2.2. Property<T> — both configurable and a Provider

`Property<T>` supports:
- **set(value)**: sets an explicit value.
- **set(provider)**: lazily links to another source.
- **convention(value/provider)**: fallback.
- **get()**: queries the value when needed.
- **isPresent()** and **getOrElse(...)**: handles absence.
- **finalizeValue()**, **finalizeValueOnRead()**, **disallowChanges()**: locks or finalizes configuration in a controlled way.

Example:

~~~groovy
def title = objects.property(String)
title.convention('Untitled')
title.set(providers.gradleProperty('documentTitle').orElse('Hello'))
~~~

If `documentTitle` is absent, `title` is `Hello` because **set(Provider)** set an explicit value source; the convention `Untitled` is not used.

### 2.3. convention and set are not the same

| API | Meaning | Override |
|---|---|---|
| **convention('Hello')** | Default when not explicitly configured | `set(...)` wins |
| **set('Hi')** | Explicit value | Another `set` can replace it if not finalized |
| **set(provider)** | Lazy computation source | No need to evaluate immediately |
| **finalizeValue()** | Queries and locks value immediately | Cannot be changed afterward |
| **finalizeValueOnRead()** | Queries on first read, then locks | Cannot be changed after first read |
| **disallowChanges()** | Prevents state mutations | Should not be called before consumer configures |

Plugins normally set **convention**; consumer `build.gradle` calls **set**. If a plugin finalizes the extension inside `apply()`, a `greeting` block below the `plugins` block may fail when trying to modify the value.

### 2.4. Collection properties

| Type | Content | Example |
|---|---|---|
| `Property<String>` | Single string | `message` |
| `Property<Boolean>` | True/false | `uppercase` |
| `Property<Integer>` | Wrapper integer | `retryCount` |
| `ListProperty<String>` | Ordered list | `tags` |
| `SetProperty<String>` | Set of unique values | `modules` |
| `MapProperty<String,String>` | Typed key-value map | `metadata` |
| `RegularFileProperty` | Single file | `outputFile` |
| `DirectoryProperty` | Single directory | `generatedDir` |
| `ConfigurableFileCollection` | Collection of files and producer relationships | `sourceFiles` |

Java generics cannot use primitive types: **Property<Boolean>**, not `Property<boolean>`.

For collection properties:
- **set(...)** sets an entire new list/map.
- **add/addAll** can append elements in `ListProperty`/`SetProperty`.
- **put/putAll** can update `MapProperty`.
- **convention(...)** remains a default, overridden by explicit state.
- For deterministic output bytes, do not rely on unguaranteed iteration order of `Map`/`Set`: sort keys/elements by a stable rule.

### 2.5. Provider.map and flatMap

~~~groovy
def name = providers.gradleProperty('recipientName')
        .orElse('Mai')
def normalized = name.map { it.strip() }
~~~

`map` creates a Provider transformed **when the value needs to be queried**. If the transformation returns another Provider, use `flatMap` instead of `Provider<Provider<T>>`:

~~~groovy
def mode = providers.gradleProperty('mode').orElse('dev')
def label = mode.flatMap { value ->
    providers.gradleProperty(value == 'prod' ? 'prodLabel' : 'devLabel')
}
~~~

The two snippets above are illustrative and do not need to be pasted into the lab's `build.gradle`. They show that value transformation lives in the **Provider graph**, without having to be evaluated when the plugin is applied.

## 3. Managed types and JavaBeans abstract getters

Gradle can automatically generate an implementation for an interface/abstract class containing recognized managed getters.

**Correct pattern:**

~~~java
import org.gradle.api.provider.Property;

public abstract class GreetingExtension {
    public abstract Property<String> getMessage();
}
~~~

The getter named **getMessage** follows JavaBeans convention, returns a supported managed property type, has public/protected visibility, and needs no separate String setter.

**Incorrect pattern:**

~~~java
// Not a JavaBeans managed getter:
public abstract Property<String> message();
~~~

For managed property getters, Gradle uses a generated/decorated implementation and automatically initializes `Property` objects. Do not manually instantiate an abstract extension with `new` or stub `Property` getters with null placeholders.

### 3.1. How is an extension registered?

In `Plugin<Project>.apply`:

~~~java
GreetingExtension extension = project.getExtensions()
        .create("greeting", GreetingExtension.class);
~~~

After the plugin is applied, consumers use:

~~~groovy
greeting {
    message.set('Hello')
}
~~~

The name **greeting** comes from the first parameter of `extensions.create`. It must not collide with extension names registered by other plugins.

### 3.2. No legacy-style setters needed

~~~java
// Do not add this setter manually to a managed type:
public void setMessage(String value) {
    // ...
}
~~~

Consumers call **getMessage().set(...)** or the corresponding property in the Groovy DSL. If maintaining an old public API is necessary, establish a migration/deprecation plan instead of bolting on legacy setters that prevent Gradle from recognizing the managed type.

### 3.3. When to use ObjectFactory?

For managed extension abstract getters, **extensions.create** suffices for Gradle to create the object. `ObjectFactory` remains useful when:
- You need to create a `Property` manually inside a non-managed class.
- You need `objects.newInstance` to create an object with constructor injection.
- You need a `domainObjectContainer` for multiple named objects.
- You need to configure complex nested objects or file collections in custom models.

Example creating a property manually:

~~~groovy
def name = objects.property(String)
name.convention('Gradle')
~~~

**This is an option for build logic**, not a reason to write manual `Property` fields and setters inside an abstract managed extension.

## 4. Design secret: wiring an extension to a task without calling get early

Picture this:

~~~text
GreetingExtension.message  : Property<String>
                |
                | task.getMessage().set(extension.getMessage())
                v
GenerateGreetingTask.message: @Input Property<String>
                |
                | Gradle queries when task needs value
                v
Generated output text
~~~

**Right:**

~~~java
task.getMessage().set(extension.getMessage());
~~~

**Poor:**

~~~java
task.getMessage().set(extension.getMessage().get());
~~~

The second version reads the value during configuration; it can freeze the default before the consumer configures it, or fail if the Provider has no value yet. The first keeps the value relationship intact until Gradle needs it.

### 4.1. No need for afterEvaluate

A code smell:

~~~groovy
afterEvaluate {
    tasks.getByName('generateGreeting').message =
            greeting.message.get()
}
~~~

- The callback runs late yet still in the configuration phase.
- `getByName` can eagerly realize the task.
- `get()` fetches the value early and breaks Provider propagation.
- The plugin becomes dependent on application/configuration order.

Using `tasks.register` and **set(Provider)** already expresses the relationship properly.

### 4.2. Extension @Input does not replace task @Input

An extension is a configuration model. Putting `@Input` solely on an extension getter **does not guarantee** Gradle tracks a task reading that extension via the Project API.

The custom task must have managed getters annotated with **@Input** or the appropriate input annotation. The plugin wires the extension provider to the task property. That is the contract required by up-to-date checks and caching.

## 5. Lab: Java 17 binary plugin, Groovy DSL consumer

The lab creates a Gradle plugin named **com.example.typed-greeting**. The plugin exposes a typed extension and a `generateGreeting` task. The task writes a UTF-8 file with 3 fixed lines using `message`, `recipient`, `uppercase`, `tags`, `metadata`, and `outputFile`.

**No server, secrets, or external libraries are needed for the plugin logic.** Optional functional tests use JUnit Jupiter.

### 5.1. Directory structure

~~~text
typed-extension-lab/
├── settings.gradle
├── build.gradle
├── gradlew                       # once Wrapper is generated
├── gradlew.bat
├── gradle/wrapper/...
├── src/main/java/demo/
│   └── ReadGreeting.java        # verifies artifact with javac/java
└── build-logic/
    ├── settings.gradle
    ├── build.gradle
    └── src/
        ├── main/java/com/example/gradle/
        │   ├── GreetingExtension.java
        │   ├── GenerateGreetingTask.java
        │   └── GreetingPlugin.java
        └── test/java/com/example/gradle/
            └── GreetingPluginFunctionalTest.java
~~~

- **build-logic** is a separate included build dedicated to compiling the plugin.
- **Root build.gradle** consumes the plugin via the plugins DSL.
- **ReadGreeting.java** is a pure Java program containing no Gradle API imports.
- Requires JDK 17 and a compatible Gradle version; use a Wrapper already generated/committed in the project or run `gradle wrapper` with a pre-installed Gradle.

### 5.2. Root settings.gradle

~~~groovy
pluginManagement {
    includeBuild('build-logic')
}

rootProject.name = 'typed-extension-lab'
~~~

`pluginManagement.includeBuild` makes the binary plugin in `build-logic` available to the root's `plugins` block. Do not use `include('build-logic')` as a normal subproject.

### 5.3. build-logic/settings.gradle

~~~groovy
rootProject.name = 'build-logic'
~~~

### 5.4. build-logic/build.gradle

~~~groovy
plugins {
    id 'java-gradle-plugin'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
}

gradlePlugin {
    plugins {
        typedGreeting {
            id = 'com.example.typed-greeting'
            implementationClass = 'com.example.gradle.GreetingPlugin'
        }
    }
}

// For TestKit/JUnit tests in the later section.
dependencies {
    testImplementation platform('org.junit:junit-bom:5.10.2')
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

tasks.named('test') {
    useJUnitPlatform()
}
~~~

**java-gradle-plugin** is a Gradle core plugin; it handles packaging plugin descriptors and the Gradle API classpath. **implementationClass** must match the Java class name. The consumer plugin ID is **com.example.typed-greeting**, not the declaration name `typedGreeting`.

### 5.5. GreetingExtension.java — public configuration API

**build-logic/src/main/java/com/example/gradle/GreetingExtension.java**

~~~java
package com.example.gradle;

import org.gradle.api.file.RegularFileProperty;
import org.gradle.api.provider.ListProperty;
import org.gradle.api.provider.MapProperty;
import org.gradle.api.provider.Property;

public abstract class GreetingExtension {

    public abstract Property<String> getMessage();

    public abstract Property<String> getRecipient();

    public abstract Property<Boolean> getUppercase();

    public abstract ListProperty<String> getTags();

    public abstract MapProperty<String, String> getMetadata();

    public abstract RegularFileProperty getOutputFile();
}
~~~

This is an **abstract Gradle-managed type** with no special fields/setters/constructors. Gradle generates the implementation. No `@Input`/`@OutputFile` annotations are needed on the extension because the extension does not execute a task.

### 5.6. GenerateGreetingTask.java — typed inputs/outputs

**build-logic/src/main/java/com/example/gradle/GenerateGreetingTask.java**

~~~java
package com.example.gradle;

import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;

import org.gradle.api.DefaultTask;
import org.gradle.api.file.RegularFileProperty;
import org.gradle.api.provider.ListProperty;
import org.gradle.api.provider.MapProperty;
import org.gradle.api.provider.Property;
import org.gradle.api.tasks.CacheableTask;
import org.gradle.api.tasks.Input;
import org.gradle.api.tasks.OutputFile;
import org.gradle.api.tasks.TaskAction;

@CacheableTask
public abstract class GenerateGreetingTask extends DefaultTask {

    @Input
    public abstract Property<String> getMessage();

    @Input
    public abstract Property<String> getRecipient();

    @Input
    public abstract Property<Boolean> getUppercase();

    @Input
    public abstract ListProperty<String> getTags();

    @Input
    public abstract MapProperty<String, String> getMetadata();

    @OutputFile
    public abstract RegularFileProperty getOutputFile();

    @TaskAction
    public void generate() throws IOException {
        String line = getMessage().get() + ", "
                + getRecipient().get() + "!";

        if (getUppercase().get()) {
            line = line.toUpperCase(Locale.ROOT);
        }

        StringBuilder text = new StringBuilder();
        text.append(line).append('\n');
        text.append("tags=")
                .append(String.join(",", getTags().get()))
                .append('\n');

        text.append("metadata=");
        boolean first = true;
        Map<String, String> sorted = new TreeMap<>(
                getMetadata().get()
        );

        for (Map.Entry<String, String> entry : sorted.entrySet()) {
            if (!first) {
                text.append(';');
            }
            text.append(entry.getKey())
                    .append(':')
                    .append(entry.getValue());
            first = false;
        }
        text.append('\n');

        File target = getOutputFile().get().getAsFile();
        Files.createDirectories(target.toPath().getParent());
        Files.writeString(
                target.toPath(),
                text.toString(),
                StandardCharsets.UTF_8
        );

        getLogger().lifecycle("Generated greeting at {}", target);
    }
}
~~~

**Reading each part:**
1. The getters are managed task properties initialized by Gradle.
2. `@Input` on **every value affecting the output bytes**.
3. `@OutputFile` on `outputFile` so Gradle knows where the artifact is created.
4. `@CacheableTask` marks the task type as cacheable when outputs are deterministic and inputs are complete.
5. `@TaskAction` calls `get()` only at execution time.
6. UTF-8, LF newline, and `Locale.ROOT` keep output consistent.
7. `TreeMap` sorts metadata keys so serialization is deterministic.
8. Does not call `project.getExtensions()` or touch `Project` state inside the task action.
9. Does not call `Files.writeString` inside `plugin.apply()`.

**Cacheability does not enable caching automatically:** Receiving `FROM-CACHE` requires the build cache to be enabled and a matching cache entry to exist. `UP-TO-DATE` can still work even when caching is disabled.

### 5.7. GreetingPlugin.java — extension and task wiring

**build-logic/src/main/java/com/example/gradle/GreetingPlugin.java**

~~~java
package com.example.gradle;

import java.util.List;
import java.util.Map;

import org.gradle.api.Plugin;
import org.gradle.api.Project;

public final class GreetingPlugin implements Plugin<Project> {

    @Override
    public void apply(Project project) {
        GreetingExtension extension = project.getExtensions()
                .create("greeting", GreetingExtension.class);

        extension.getMessage().convention("Hello");
        extension.getRecipient().convention("Gradle");
        extension.getUppercase().convention(false);
        extension.getTags().convention(List.of("general"));
        extension.getMetadata().convention(
                Map.of("module", "demo")
        );
        extension.getOutputFile().convention(
                project.getLayout().getBuildDirectory()
                        .file("generated/greeting.txt")
        );

        project.getTasks().register(
                "generateGreeting",
                GenerateGreetingTask.class,
                task -> {
                    task.setGroup("documentation");
                    task.setDescription(
                            "Generates a greeting from typed properties"
                    );

                    task.getMessage().set(
                            extension.getMessage()
                    );
                    task.getRecipient().set(
                            extension.getRecipient()
                    );
                    task.getUppercase().set(
                            extension.getUppercase()
                    );
                    task.getTags().set(
                            extension.getTags()
                    );
                    task.getMetadata().set(
                            extension.getMetadata()
                    );
                    task.getOutputFile().set(
                            extension.getOutputFile()
                    );
                }
        );
    }
}
~~~

**Focus of the lesson:**
- `extensions.create` registers the typed `greeting` extension.
- `convention` sets defaults for consumer overrides.
- `tasks.register` registers the task lazily.
- Every **`task.getX().set(extension.getX())`** wires the Provider, **without calling `extension.getX().get()`**.
- `OutputFile` convention uses a `buildDirectory` Provider, not a fixed root disk path.
- `Plugin.apply` creates no files, does not wait for `afterEvaluate`, and invokes no task actions.

### 5.8. Root build.gradle — Groovy DSL consumer

**typed-extension-lab/build.gradle**

~~~groovy
plugins {
    id 'com.example.typed-greeting'
}

greeting {
    message.set('Hello')

    // -PrecipientName=Lan will override default Mai from Provider.
    recipient.set(
        providers.gradleProperty('recipientName').orElse('Mai')
    )

    uppercase.set(false)
    tags.set(['gradle', 'java17'])
    metadata.set([kind: 'lesson', level: 'basic'])

    outputFile.set(
        layout.buildDirectory.file('generated/greeting.txt')
    )
}
~~~

**Notes:**
- This is Gradle **Groovy DSL** even though the plugin implementation is **Java 17**.
- The extension is named `greeting`, so the block must match that name.
- `getMessage()` is exposed by the Groovy DSL under the short name `message`.
- `recipient.set(Provider)` preserves the lazy value from the Gradle property.
- `metadata` is `MapProperty<String,String>`, not a raw Map on `project.ext`.
- The root does not need the `application`/`java` plugin just to run `generateGreeting`.

### 5.9. Running the lab

Linux/macOS:

~~~bash
./gradlew generateGreeting --console=plain
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat generateGreeting --console=plain
~~~

When the task executes, it produces:

~~~text
build/generated/greeting.txt
~~~

**Exact UTF-8 content of the file:**

~~~text
Hello, Mai!
tags=gradle,java17
metadata=kind:lesson;level:basic
~~~

Gradle's task log may include other lines (task name, UP-TO-DATE status, BUILD SUCCESSFUL...), so do not confuse **file content** with **the stdout of the entire Gradle invocation**.

### 5.10. Changing values via CLI without modifying the plugin

~~~bash
./gradlew generateGreeting -PrecipientName=Lan --console=plain
~~~

The Provider value from `build.gradle` is now `Lan`. The file becomes:

~~~text
Hello, Lan!
tags=gradle,java17
metadata=kind:lesson;level:basic
~~~

Changing an input causes the task to execute or restore the matching cached output. There is no need to modify the Java plugin code or use `afterEvaluate`.

If the consumer replaces `recipient.set(Provider)` with a fixed `recipient.set('Mai')`, `-PrecipientName=Lan` will **not automatically overwrite** that explicit value.

### 5.11. Testing uppercase

Edit the `greeting` block in root `build.gradle`:

~~~groovy
greeting {
    message.set('Hello')
    recipient.set('Mai')
    uppercase.set(true)
    tags.set(['gradle', 'java17'])
    metadata.set([kind: 'lesson', level: 'basic'])
    outputFile.set(layout.buildDirectory.file('generated/greeting.txt'))
}
~~~

After running the task to update the output:

~~~text
HELLO, MAI!
tags=gradle,java17
metadata=kind:lesson;level:basic
~~~

`Locale.ROOT` keeps uppercase consistent across machines. After the experiment, restore `uppercase.set(false)` and the `recipient` Provider if you want to continue with the baseline.

### 5.12. Without a greeting block

Apply only the plugin:

~~~groovy
plugins {
    id 'com.example.typed-greeting'
}
~~~

The conventions in `plugin.apply()` produce the default output:

~~~text
Hello, Gradle!
tags=general
metadata=module:demo
~~~

This proves `convention` is merely a default that the consumer's `set` can replace. If the plugin forces `finalizeValue()` before `build.gradle` configures it, overriding will fail—hence do not finalize prematurely.

## 6. Verifying the artifact with pure Java 17

Gradle plugin classes need the Gradle API to compile; you cannot run `GreetingPlugin.java` standalone with `javac`/`java` lacking the Gradle API. However, the text file generated by the plugin can be verified with a small Java 17 program.

### 6.1. src/main/java/demo/ReadGreeting.java

~~~java
package demo;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public final class ReadGreeting {
    private ReadGreeting() {
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Expected one output file argument"
            );
        }

        String content = Files.readString(
                Path.of(args[0]),
                StandardCharsets.UTF_8
        );
        System.out.print(content);
    }
}
~~~

The reader requires no Gradle API and simply prints bytes/text from the file created by the plugin.

### 6.2. Linux/macOS

Restore the consumer configuration as in section 5.8, then:

~~~bash
./gradlew generateGreeting --console=plain
mkdir -p build/manual-classes
javac -encoding UTF-8 -d build/manual-classes \
  src/main/java/demo/ReadGreeting.java
java -cp build/manual-classes demo.ReadGreeting \
  build/generated/greeting.txt
~~~

**Exact stdout of Java ReadGreeting.main:**

~~~text
Hello, Mai!
tags=gradle,java17
metadata=kind:lesson;level:basic
~~~

### 6.3. Windows PowerShell

~~~powershell
.\gradlew.bat generateGreeting --console=plain
New-Item -ItemType Directory -Force build\manual-classes | Out-Null
javac -encoding UTF-8 -d build\manual-classes src\main\java\demo\ReadGreeting.java
java -cp build\manual-classes demo.ReadGreeting build\generated\greeting.txt
~~~

The Java reader produces the same three lines of output. The classpath separator does not matter here because `-cp` has only one directory.

**Do not treat running the Reader as a TestKit plugin test:** the Reader only checks the output file, whereas TestKit checks plugin wiring in a temporary Gradle build.

## 7. File types in extensions: avoid using String paths

For an input file:

~~~java
public abstract RegularFileProperty getSpecFile();
~~~

Custom task has getter:

~~~java
@InputFile
@PathSensitive(PathSensitivity.RELATIVE)
public abstract RegularFileProperty getSpecFile();
~~~

This snippet illustrates a different task, not `GenerateGreetingTask.java`. When a task reads the contents of a spec file, `@InputFile` helps Gradle track **file contents**, rather than merely storing a String filename.

For output files:
- Use **@OutputFile RegularFileProperty**.
- Set default with `project.layout.buildDirectory.file(...)`.
- Write the file inside `@TaskAction`.
- Avoid multiple tasks owning the same output file.

For an output directory:

~~~java
@OutputDirectory
public abstract DirectoryProperty getGeneratedDirectory();
~~~

For multiple input files:

~~~java
@InputFiles
@PathSensitive(PathSensitivity.RELATIVE)
public abstract ConfigurableFileCollection getSources();
~~~

These are getters of a **task type**, requiring imports of the corresponding annotations and class types in the real Java file.

**You cannot replace all of them with `Property<File>` or `ListProperty<String>` paths** and still expect Gradle to automatically understand producer dependencies, file snapshots, and path normalization.

## 8. Optional properties and validation

If a value is truly optional:

~~~java
@Optional
@Input
public abstract Property<String> getDescription();
~~~

The task can read:

~~~java
String description = getDescription().getOrElse("");
~~~

**Do not call `get()` on a Property without a value expecting it to return null.** Gradle can throw a missing-value error.

If you want a required value, omit `convention` and let Gradle/task validation report the missing input when the task is needed. For values with reasonable defaults, use `convention` to ensure a value is available.

### 8.1. Domain validation vs. type checking

A typed `Property<Integer>` only guarantees the value is an `Integer`; it does not automatically enforce that retries are in `0..20`.

Example inside a task action:

~~~java
int maxRetries = getMaxRetries().get();
if (maxRetries < 0 || maxRetries > 20) {
    throw new org.gradle.api.GradleException(
            "maxRetries must be between 0 and 20"
    );
}
~~~

This is a snippet from a different task; the main lab has no `maxRetries`. For Provider-based values, place domain validation where the value can be validly queried, rather than calling `get()` en masse inside `Plugin.apply()` to "check early" and break laziness.

### 8.2. Nested managed configuration

Large plugins may have groups:

~~~text
report {
    output {
        format = 'html'
        prettyPrint = true
    }
}
~~~

Instead of a raw `Map<String,Object>` for the `output` group, you can use a **managed nested type** with `Property<String> getFormat()` and `Property<Boolean> getPrettyPrint()`.

If the task needs to track the nested object, put **@Nested** on the task getter and ensure nested getters have appropriate input annotations. Do not assume `@Nested` automatically makes any arbitrary object/field valid for caching.

For multiple named objects (`dev`/`staging`/`prod`), consider **NamedDomainObjectContainer<T>** to get identities and typed configuration actions.

## 9. Functional tests for plugins using Gradle TestKit

Gradle TestKit tests a plugin from the consumer's perspective: it creates a temporary Gradle build, applies the plugin ID, configures the extension, runs tasks, and compares output.

`build-logic/build.gradle` in section 5.4 already declared JUnit Jupiter and `useJUnitPlatform`. The Gradle Plugin Development Plugin provides the TestKit plugin-under-test metadata needed for **withPluginClasspath()** during tests.

### 9.1. GreetingPluginFunctionalTest.java

**build-logic/src/test/java/com/example/gradle/GreetingPluginFunctionalTest.java**

~~~java
package com.example.gradle;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import org.gradle.testkit.runner.BuildResult;
import org.gradle.testkit.runner.GradleRunner;
import org.gradle.testkit.runner.TaskOutcome;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class GreetingPluginFunctionalTest {

    @TempDir
    Path projectDir;

    @Test
    void generatesFileUsingTypedExtension() throws IOException {
        Files.writeString(
                projectDir.resolve("settings.gradle"),
                "rootProject.name = 'plugin-test'\n",
                StandardCharsets.UTF_8
        );

        String script = String.join(
                "\n",
                "plugins { id 'com.example.typed-greeting' }",
                "greeting {",
                "    message.set('Hello')",
                "    recipient.set('Test')",
                "    uppercase.set(true)",
                "    tags.set(['unit'])",
                "    metadata.set([suite: 'functional'])",
                "    outputFile.set(",
                "        layout.buildDirectory.file('generated/greeting.txt')",
                "    )",
                "}",
                ""
        );

        Files.writeString(
                projectDir.resolve("build.gradle"),
                script,
                StandardCharsets.UTF_8
        );

        BuildResult result = GradleRunner.create()
                .withProjectDir(projectDir.toFile())
                .withArguments("generateGreeting", "--stacktrace")
                .withPluginClasspath()
                .build();

        assertNotNull(result.task(":generateGreeting"));
        assertEquals(
                TaskOutcome.SUCCESS,
                result.task(":generateGreeting").getOutcome()
        );

        String output = Files.readString(
                projectDir.resolve("build/generated/greeting.txt"),
                StandardCharsets.UTF_8
        );

        assertEquals(
                "HELLO, TEST!\n"
                        + "tags=unit\n"
                        + "metadata=suite:functional\n",
                output
        );
    }
}
~~~

**This is a complete functional test for the happy path:**
- `@TempDir` creates a temporary Gradle workspace.
- The test writes `settings.gradle` and `build.gradle` like a user.
- `GradleRunner.withPluginClasspath` loads the plugin under test.
- The `generateGreeting` task must exist and succeed.
- The output file must match the exact expected UTF-8 string.
- Does not depend on console logs, which can vary across Gradle versions.

### 9.2. Running TestKit

From the project root:

~~~bash
./gradlew -p build-logic test --console=plain
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat -p build-logic test --console=plain
~~~

Run only a specific test class:

~~~bash
./gradlew -p build-logic test \
  --tests "com.example.gradle.GreetingPluginFunctionalTest"
~~~

Requires JUnit dependencies to be resolved and compatible Gradle/JDK. If the TestKit build fails, inspect the stacktrace/test report instead of deleting assertions or stripping task type annotations.

### 9.3. Additional cases worth testing

1. No `greeting` block → uses conventions.
2. `-PrecipientName` changes output when the build script uses a Provider from the property.
3. `uppercase` true/false produce the two corresponding outputs.
4. Changing an input makes the task out-of-date when needed.
5. Second unchanged run yields `UP-TO-DATE` while output remains valid.
6. Enabling build cache restores output when the cache key matches.
7. `--configuration-cache` can store and reuse configuration.
8. Changing `outputFile` still writes valid output at the right location.
9. Missing required value reports a clear error.
10. Metadata map with different key insertion order still yields deterministic output.
11. Task writes no file when only `./gradlew help` is requested.
12. Wrong-type configuration reports an error rather than silently casting.

These are **extension suggestions**, not tests already executed in this lesson.

## 10. Managed properties, UP-TO-DATE, and the Configuration Cache

### 10.1. When does Gradle skip a task?

The `GenerateGreetingTask` declares every value affecting output with `@Input` and the file with `@OutputFile`. If the task has already run successfully and inputs/outputs are unchanged, the task can report:

~~~text
> Task :generateGreeting UP-TO-DATE
~~~

If the build cache is enabled and a valid cache entry exists:

~~~text
> Task :generateGreeting FROM-CACHE
~~~

**In both cases, `@TaskAction` is not re-run in that invocation.** They differ from a task executing yet generating a file with the same content as before.

### 10.2. Testing caching properly

~~~bash
./gradlew generateGreeting --console=plain
./gradlew generateGreeting --console=plain
./gradlew generateGreeting --build-cache --console=plain
./gradlew generateGreeting --rerun-tasks --no-build-cache --console=plain
~~~

- Run 1 may execute if no output exists yet.
- Run 2 may be `UP-TO-DATE`.
- `--build-cache` enables cache lookup/store, though it does not guarantee `FROM-CACHE`.
- `--rerun-tasks` forces task graph execution rather than normal up-to-date/cache shortcuts.
- Exact results also depend on workspace and cache state.

### 10.3. Configuration Cache differs from output cache

~~~bash
./gradlew generateGreeting --configuration-cache --console=plain
./gradlew generateGreeting --configuration-cache --console=plain
~~~

The Configuration Cache reduces configuration/task graph work on compatible invocations; it is **not** storage for `greeting.txt`. Tasks still have their own outcomes: executed, `UP-TO-DATE`, `FROM-CACHE`, or otherwise.

Designing tasks with managed `@Input`/`@Output` properties and avoiding reading `Project` inside task actions is an important step toward Configuration Cache compatibility.

**Never claim managed properties alone guarantee compatibility:** Other callbacks, build services, classloaders, custom plugins, or actions can still violate Configuration Cache requirements.

### 10.4. Project references inside a task action are an anti-pattern

~~~java
// Do not use this in GenerateGreetingTask.
@TaskAction
public void badAction() {
    String message = getProject()
            .getExtensions()
            .getByType(GreetingExtension.class)
            .getMessage()
            .get();
    getLogger().lifecycle(message);
}
~~~

The task action accesses the Project model at execution time without declaring the task's own `@Input` Property. A better design is wiring the extension Provider to the task's `@Input` property in `plugin.apply` and having the task action read only `getMessage().get()`.

### 10.5. Do not perform I/O inside Plugin.apply()

Anti-pattern:

~~~java
// Illustrative anti-pattern:
public void apply(Project project) {
    java.nio.file.Files.writeString(
            java.nio.file.Path.of("build/greeting.txt"),
            "Hello"
    );
}
~~~

Beyond the checked exception issue in this snippet, it is fundamentally wrong: even when a user runs `./gradlew help`, the plugin performs a side effect. Gradle sees no task input/output contract. **I/O must live inside `@TaskAction` of a task with `@OutputFile`**.

## 11. API design considerations

### 11.1. Do not use String paths for all file types

| Problem | Appropriate typed API |
|---|---|
| User selects an input file | `RegularFileProperty` |
| Task creates an output file | `@OutputFile RegularFileProperty` |
| Task creates an output directory | `@OutputDirectory DirectoryProperty` |
| Task reads multiple input files | `@InputFiles ConfigurableFileCollection` |
| Task accepts a string value | `Property<String>` |
| Task accepts an ordered list | `ListProperty<T>` |
| Task accepts key-value config | `MapProperty<K,V>` |

Paths can be constructed via `project.layout.buildDirectory.file(...)` or `dir(...)`. File inputs need normalization depending on whether paths matter or do not matter to the result.

### 11.2. Do not finalize extensions too early

If inside `Plugin.apply()` you call `extension.getMessage().finalizeValue()`, the consumer is locked out before finishing configuration. The line `message.set('Hello')` inside `greeting {}` can fail.

Finalize only when immutability is needed at the right lifecycle point. Gradle already finalizes task properties when a task executes; do not use finalization to patch broken lazy wiring.

### 11.3. Typed validation still needs business rules

`Property<Integer>` for `retryCount` does not guarantee values `0..10`. `Property<String>` for a URL does not guarantee a valid URL. Production plugins need validation with clear messages at the appropriate time.

If a Provider value is only available when the task is requested, validate at task input/action time rather than forcing `get()` at configuration time.

### 11.4. Secrets are not automatically safe just by using Property<T>

A managed `Property` does not encrypt tokens. Avoid:
- Printing secrets to loggers or reports.
- Putting secrets into cached outputs.
- Marking tasks with network side effects as `@CacheableTask` without review.
- Using `@Internal` to hide a value that actually affects task output, leading to incorrect caching.

For credentials, use environment-appropriate APIs/secret managers and proper cache policies. A task uploading an artifact remotely is usually not a pure deterministic cacheable file-generation task.

### 11.5. Multi-project builds and ownership

Each project has its own extensions and tasks. If `:app` needs an artifact from `:core`, use a project dependency/outgoing artifact variant. Never use `project(':core').extensions` or `project(':core').tasks` as an internal state-sharing channel. This is crucial for Isolated Projects and maintainable build logic.

## 12. Troubleshooting real-world errors

### Error 1 — Unknown property greeting

**Cause:** Plugin not applied or extension not registered.

**Fix:** Check the main `plugins` block, plugin ID, and `project.extensions.create("greeting", GreetingExtension.class)`. Do not add `afterEvaluate` to wait for a nonexistent extension.

### Error 2 — Plugin with ID com.example.typed-greeting not found

**Cause:** Missing `pluginManagement.includeBuild('build-logic')`, `java-gradle-plugin` not configured, or wrong `implementationClass`/ID.

**Fix:** Check root `settings.gradle`, `build-logic/build.gradle`, and `GreetingPlugin.java` package. Do not add the plugin portal expecting it to find an unbuilt local plugin.

### Error 3 — Could not create an instance of GreetingExtension

**Cause:** Managed getter violates JavaBeans convention, unsupported getter type, or abstract class has another abstract method Gradle cannot implement.

**Fix:** Public abstract `getX()` returning `Property`/`ListProperty`/`MapProperty`/`RegularFileProperty`; avoid incompatible setters and constructors. For constructor injection, use `@Inject`/`ObjectFactory` per API.

### Error 4 — Cannot query value because it has no value available

**Cause:** Property was never set and has no convention, and the task calls `get()`.

**Fix:** Set a convention if there is a default; if required, give clear messaging/validation rather than falling back to null silently.

### Error 5 — Configured in greeting {} yet task still uses default

**Cause:** Plugin queried `extension.getMessage().get()` early instead of `set(Provider)`, or finalized the extension before consumer `set`.

**Fix:** `task.getMessage().set(extension.getMessage());` no `afterEvaluate` needed.

### Error 6 — Cannot modify property after it has been finalized

**Cause:** `finalizeValue`/`disallowChanges` called too early.

**Fix:** Let the consumer configure before finalizing, keep lazy relationships, and use conventions.

### Error 7 — String "false" does not behave like Boolean false

**Cause:** Dynamic map or misunderstood Groovy coercion.

**Fix:** `Property<Boolean>` and `uppercase.set(false)` with a Boolean literal.

### Error 8 — Task reports UP-TO-DATE even though business input changed

**Cause:** Task failed to declare an output-affecting value with `@Input` or plugin stored a stale value at configuration time.

**Fix:** Audit every `getX()` inside `@TaskAction`, ensure proper `@Input` and Provider wiring.

### Error 9 — Task always re-runs even when data is unchanged

**Cause:** Nondeterministic inputs, output missing `@OutputFile`, file deleted/modified outside Gradle, or unsuitable caching.

**Fix:** Check `--info` logs, outputs, `@Input` model, and external factors; do not just force `UP-TO-DATE`.

### Error 10 — Output file in the wrong directory

**Cause:** Used `new File("build/...")` relative to process working directory or hard-coded a path.

**Fix:** `RegularFileProperty` and `project.layout.buildDirectory.file(...)` so Gradle uses the proper project layout.

### Error 11 — Files.writeString throws NoSuchFileException

**Cause:** Parent directory does not exist yet.

**Fix:** `Files.createDirectories(target.toPath().getParent())` before writing, as in the lab task.

### Error 12 — Changing metadata produces different output ordering

**Cause:** Unstable Map serialization.

**Fix:** Use `TreeMap`/sorted keys for deterministic output, especially with `@CacheableTask`.

### Error 13 — A Gradle Property -P does not change output

**Cause:** Consumer set a literal value instead of a Provider, or wrong property name.

**Fix:** `recipient.set(providers.gradleProperty('recipientName').orElse('Mai'))` and pass `-PrecipientName=Lan`.

### Error 14 — ConfigCache fails when @TaskAction reads Project

**Cause:** Task execution reads `Project.extensions` or `Project.version`.

**Fix:** Pass managed inputs into the task from `plugin.apply` and hold no `Project` reference in the task action.

### Error 15 — Task creates file when running only ./gradlew help

**Cause:** I/O lives in `Plugin.apply` or a configuration closure.

**Fix:** Move into `@TaskAction` with `@OutputFile`; `help` should not generate the greeting artifact.

### Error 16 — TestKit does not run

**Cause:** Test placed in wrong source set, missing JUnit Jupiter runtime, Gradle TestKit plugin classpath unconfigured, or Java/Gradle compatibility mismatch.

**Fix:** Check `build-logic/src/test/java`, `junit-bom`/`testRuntimeOnly` launcher, `java-gradle-plugin`, and `GradleRunner.withPluginClasspath`.

### Error 17 — File path declared as @Input String fails to invalidate when contents change

**Cause:** Gradle tracks the String path without knowing file contents are an input.

**Fix:** `@InputFile RegularFileProperty` with suitable path sensitivity; `project.layout`/Provider wiring.

### Error 18 — A task with remote side effects is annotated @CacheableTask

**Cause:** Task is no longer pure artifact generation; skipping the action can skip an actual upload.

**Fix:** Design a separate upload task and cache policy; never assume typed properties make remote side effects cacheable.

### Error 19 — ListProperty.set overwrites existing tags

**Cause:** `set` sets a new explicit collection, not an append.

**Fix:** Use `add`/`addAll` when you want to append elements.

### Error 20 — Plugin already has a typed extension yet still uses afterEvaluate to fetch values

**Cause:** Plugin reads scalar values too early or has broken wiring.

**Fix:** Use `task.getX().set(extension.getX())` and lazy task registration; the callback is unnecessary.

## 13. Pre-release extension design checklist

1. Extension name is clear and does not collide with common extensions.
2. Public API exposes typed managed getters following JavaBeans `getX()`.
3. No unsupported abstract methods/setters inside the managed class.
4. No hidden `Project` state reads inside task actions.
5. Defaults use `convention`, not premature locking.
6. Required properties produce clear error messages.
7. File properties use `RegularFileProperty`/`DirectoryProperty` instead of Strings.
8. Collections use `ListProperty`/`MapProperty`/`SetProperty` with proper semantics.
9. Task registrations use `tasks.register` and `TaskProvider`.
10. Extension values are wired via task `Property.set(Provider)`.
11. All data affecting outputs has an input annotation.
12. Output files/dirs have annotations and an exclusive producer where appropriate.
13. Task is deterministic if marked `@CacheableTask`.
14. No side effects inside `plugin.apply`.
15. Task actions do not read Project/Settings/Gradle models.
16. Gradle property/env Providers are used intentionally.
17. No logging of tokens/secrets.
18. Includes a functional TestKit test and at least one negative test.
19. Tested `UP-TO-DATE`, build cache, and Configuration Cache per policy.
20. Migration guide provided when extension API changes.
21. Groovy/Kotlin DSL docs match actual getter names and plugin ID.
22. Plugin verified on all Gradle/JDK versions supported by the team.

## 14. Exercises and suggested answers

**Exercise 1.** Is an extension's primary job collecting configuration or performing I/O?  
**Answer:** Collecting configuration. The task action creates artifacts.

**Exercise 2.** How do `Provider<String>` and `Property<String>` differ?  
**Answer:** `Provider` reads values lazily; `Property` also has `set`/`convention` for configuration.

**Exercise 3.** Why is `Property<boolean>` invalid in Java?  
**Answer:** Generic type arguments must be reference types; use `Boolean`.

**Exercise 4.** What should the managed getter for `message` be named?  
**Answer:** `getMessage()` per JavaBeans convention.

**Exercise 5.** Why not `new GreetingExtension()` directly?  
**Answer:** It is an abstract managed type; Gradle creates the implementation via `extensions.create`.

**Exercise 6.** Difference between `set` and `convention`?  
**Answer:** `convention` is a fallback; an explicit `set` value wins over `convention` if not finalized.

**Exercise 7.** Why is `task.message.set(extension.message)` better than `task.message.set(extension.message.get())`?  
**Answer:** Preserves the Provider relationship and avoids querying the value prematurely.

**Exercise 8.** Is putting `@Input` only on the extension enough for Gradle to cache a task correctly?  
**Answer:** No. The task must have proper `@Input`/`@Output` annotations and wiring.

**Exercise 9.** Should an output file use `Property<String>` or `RegularFileProperty`?  
**Answer:** `RegularFileProperty` with `@OutputFile` on the task.

**Exercise 10.** If a Property has neither a value nor a convention, what happens when calling `get()`?  
**Answer:** Gradle throws a missing-value error rather than returning null by default.

**Exercise 11.** In the lab, why can `-PrecipientName=Lan` change the content?  
**Answer:** The consumer passes `providers.gradleProperty('recipientName').orElse('Mai')` to `recipient.set`.

**Exercise 12.** Does a task with `@CacheableTask` always get `FROM-CACHE`?  
**Answer:** No. Depends on build cache being enabled, a valid cache key/entry, and missing/matching outputs.

**Exercise 13.** Why is output metadata sorted with `TreeMap`?  
**Answer:** For deterministic ordering and stable cacheable output bytes.

**Exercise 14.** When tracking an input file, should you track the String path or file contents?  
**Answer:** `@InputFile` + `RegularFileProperty`, with appropriate path sensitivity.

**Exercise 15.** Why not read an extension via `Project.getExtensions` inside `@TaskAction`?  
**Answer:** It couples execution to Project state, easily violates the Configuration Cache, and lacks input modeling.

**Exercise 16.** When needing multiple named environment objects, what should you use besides `Map<String,Object>`?  
**Answer:** `NamedDomainObjectContainer` of typed managed elements.

**Exercise 17.** Why not finalize an extension inside `Plugin.apply()`?  
**Answer:** The consumer has not finished configuring it yet; `set` calls may be rejected.

**Exercise 18.** What does TestKit test that `javac`/`java` Reader does not?  
**Answer:** Plugin application, DSL registration, and task wiring/outcomes inside a temporary Gradle build.

**Exercise 19.** With the same output file, if the task reports `UP-TO-DATE`, does `@TaskAction` re-run?  
**Answer:** No, the task action is skipped.

**Exercise 20.** Is a secret string inside a typed `Property` automatically encrypted?  
**Answer:** No. Dedicated credentials/logging/cache policies are required.

**Exercise 21.** When `ListProperty.set([...])` is called twice, are the two lists concatenated?  
**Answer:** No. The later `set` replaces the explicit collection; use `add`/`addAll` to append.

**Exercise 22.** Why do typed extensions help multi-project migration?  
**Answer:** Each project applies/configures a clean API on its own, without touching `Project.extensions` in other modules.

## 15. Official documentation

- [Gradle User Manual — Binary Plugins](https://docs.gradle.org/current/userguide/implementing_gradle_plugins_binary.html): plugin/extension/task anatomy, managed getters, conventions, and lazy wiring.
- [Gradle User Manual — Gradle Plugin Development Plugin](https://docs.gradle.org/current/userguide/java_gradle_plugin.html): `java-gradle-plugin`, descriptors, and `validatePlugins`.
- [Gradle User Manual — Properties and Providers](https://docs.gradle.org/current/userguide/properties_providers.html): Gradle-managed types, JavaBeans properties, and Provider APIs.
- [Gradle User Manual — Configuring Tasks Lazily](https://docs.gradle.org/current/userguide/lazy_configuration.html): `set`, `convention`, `map`, `flatMap`, finalization, and typed file properties.
- [Gradle User Manual — Managed Types and Properties](https://docs.gradle.org/current/userguide/custom_gradle_types.html): `Property` types and interface/abstract managed objects.
- [Gradle User Manual — Developing Custom Tasks](https://docs.gradle.org/current/userguide/implementing_custom_tasks.html): `DefaultTask`, `@TaskAction`, `@Input`/`@Output`.
- [Gradle User Manual — Incremental Build](https://docs.gradle.org/current/userguide/incremental_build.html): task inputs/outputs and `UP-TO-DATE` behavior.
- [Gradle User Manual — Build Cache](https://docs.gradle.org/current/userguide/build_cache.html): task caching and cacheability.
- [Gradle User Manual — Configuration Cache Requirements](https://docs.gradle.org/current/userguide/configuration_cache_requirements.html): `Project` references in task actions and Gradle configuration state.
- [Gradle User Manual — Gradle TestKit](https://docs.gradle.org/current/userguide/test_kit.html): `GradleRunner` and `withPluginClasspath`.
- [Gradle API — Property](https://docs.gradle.org/current/javadoc/org/gradle/api/provider/Property.html): `set`/`convention`/finalization.
- [Gradle API — ListProperty](https://docs.gradle.org/current/javadoc/org/gradle/api/provider/ListProperty.html): `add`/`addAll`/`set`.
- [Gradle API — MapProperty](https://docs.gradle.org/current/javadoc/org/gradle/api/provider/MapProperty.html): `put`/`putAll`/`set`.
- [Gradle API — RegularFileProperty](https://docs.gradle.org/current/javadoc/org/gradle/api/file/RegularFileProperty.html): typed regular file Provider.

**Remember:** Declare extensions using **abstract JavaBeans managed getters**, set defaults with **convention**, let consumers use **set**, and wire values via **task Property.set(extension Property)** instead of calling `get()` early. Place **@Input/@OutputFile** on the task, create outputs inside **@TaskAction**, and use TestKit to verify the plugin DSL. Managed properties improve clarity, lazy wiring, and integration with Gradle caching, yet do not replace proper input/output modeling, protecting secrets, or testing business correctness.
