# Plugin Project Structure and the Java Gradle Plugin Development Plugin

## 1. Goal: turning repetitive build logic into a testable Gradle plugin

When an organization has multiple Java applications or libraries, build rules can easily get copied across many `build.gradle` files: creating tasks, configuring Java toolchains, checking licenses, normalizing resources, exporting reports, running integration tests, or setting module conventions. The copy/paste approach has drawbacks:

- The same bug has to be fixed in multiple projects.
- Developers may forget to apply a rule.
- It is hard to test build logic in isolation with PASS/FAIL cases.
- There is no clear plugin ID and version to share.
- Tasks written directly in build scripts easily cause side effects/configuration-cache issues.
- When publication or the Gradle API changes, there is no unified place to manage compatibility.

A **Gradle binary plugin** solves this by packaging Java/Groovy/Kotlin code into a JAR, publishing a plugin ID, and implementing `Plugin<Project>`. Other builds apply the plugin via `plugins { id '...' }` and use the tasks/extensions created by the plugin.

This lesson belongs to the **Plugin Development** topic, focusing on **the structure of a standalone plugin project** and the core `java-gradle-plugin` (*Java Gradle Plugin Development plugin*).

**After this lesson, you will be able to:**
1. Distinguish between script plugins, precompiled script plugins, and binary plugins.
2. Declare `id 'java-gradle-plugin'` and `gradlePlugin { plugins { ... } }` using the Gradle Groovy DSL.
3. Create a Java 17 plugin using `Plugin<Project>`, a Gradle-managed extension, and a typed task with `@Input` and `@OutputFile`.
4. Understand `gradleApi()`, plugin descriptors in `META-INF/gradle-plugins`, `pluginDescriptors`, `validatePlugins`, and `pluginUnderTestMetadata`.
5. Write a JUnit 5 + Gradle TestKit functional test using `GradleRunner.withPluginClasspath()` and verify actual output.
6. Apply an unpublished plugin in another build via `pluginManagement { includeBuild(...) }`.
7. Distinguish between the plugin implementation artifact and the plugin marker artifact when using `maven-publish`.
8. Recognize common pitfalls involving plugin IDs, implementation classes, classpaths, TestKit, Gradle/JDK versions, and publishing.
9. Design plugins to avoid eager configuration, reading files during configuration, or unintentionally mutating other projects.

The examples use **Java 17**, **Gradle Groovy DSL**, and the Gradle Wrapper. The command is `./gradlew` on Unix-like systems and `.\gradlew.bat` on Windows PowerShell. For a Java 17 plugin, the consumer's Gradle runtime must run on a compatible JVM in order to load the plugin classes.

## 2. Three ways to share build logic in Gradle

| Approach | Definition | Suitable use cases | Reusability |
| --- | --- | --- | --- |
| **Script plugin** | A `.gradle` file applied via `apply from: ...` | Small/legacy logic, less recommended for new builds | Limited, hard to test/version |
| **Precompiled script plugin** | `.gradle.kts` or `.gradle` compiled in build-logic | Short convention plugins, close to the DSL | Good within a repository or included build |
| **Binary plugin** | Java/Kotlin/Groovy class implementing `Plugin<T>`, packaged JAR | Complex logic, plugin APIs, task types/extensions, sharing across many builds | Good, can be versioned and published |

This lesson builds a **binary plugin in Java**, not to be confused with merely adding a custom task to `build.gradle`.

Gradle has several plugin target types:
- `Plugin<Project>`: applied to a Gradle **Project**, e.g., creating tasks/extensions for a module.
- `Plugin<Settings>`: applied to the Settings lifecycle, typically to control settings/plugin management.
- `Plugin<Gradle>`: applied to the Gradle object for certain invocation-level logic.

In this lesson, we choose **`Plugin<Project>`** because the task is to create a task within a project. Do not attach a project plugin to `settings.gradle` as if it were a Settings plugin.

### 2.1. What is `java-gradle-plugin`?

`java-gradle-plugin` is a **core Gradle plugin** that helps authors **develop Gradle plugins in a Java/JVM project**. It:

- Automatically applies the **Java Library plugin** (`java-library`).
- Adds the Gradle API to `compileOnlyApi` via `gradleApi()` so plugin code compiles against `org.gradle.api.*`.
- Provides **Gradle TestKit** support for tests.
- Reads `gradlePlugin.plugins` declarations to generate plugin descriptors.
- Creates the `pluginDescriptors`, `pluginUnderTestMetadata`, and `validatePlugins` tasks.
- Assists in configuring plugin marker publications when `maven-publish`/`ivy-publish` is also applied.
- Connects plugin development with Java source set conventions and the plugin test classpath.

Therefore, for a standard Java binary plugin, you **do not need** to manually write `src/main/resources/META-INF/gradle-plugins/<id>.properties` if you have declared the plugin in `gradlePlugin.plugins`. The Plugin Development plugin generates the descriptor so Gradle can discover the plugin class.

**Distinction:** `java-gradle-plugin` is not an ordinary Java plugin that consumers must apply to **use** your plugin. It belongs to the **plugin-building project**. Consumers only apply **the plugin ID you define**.

## 3. Structure of a standalone binary plugin project

For example, a plugin creates a text file containing a greeting, configurable via a `greeting` extension and a `writeGreeting` task:

~~~text
greeting-plugin/
├── settings.gradle
├── build.gradle
├── src/
│   ├── main/
│   │   └── java/
│   │       └── dev/
│   │           └── acme/
│   │               └── greeting/
│   │                   ├── GreetingPlugin.java
│   │                   ├── GreetingExtension.java
│   │                   ├── GreetingTask.java
│   │                   └── GreetingText.java
│   └── test/
│       └── java/
│           └── dev/
│               └── acme/
│                   └── greeting/
│                       └── GreetingPluginFunctionalTest.java
├── consumer/
│   ├── settings.gradle
│   └── build.gradle
├── gradlew
├── gradlew.bat
└── gradle/
    └── wrapper/
        ├── gradle-wrapper.jar
        └── gradle-wrapper.properties
~~~

**Scope:**
- Root `greeting-plugin` is **one Gradle build** dedicated to producing the binary plugin.
- `src/main/java` contains the code packaged into the plugin JAR.
- `src/test/java` contains the plugin's functional tests, not included in the plugin artifact.
- `consumer` is a **separate Gradle build**, with its own `settings.gradle` to test using the plugin via an included build. Root `settings.gradle` does not `include 'consumer'`, so consumer is **not** a subproject of the plugin producer.
- The Gradle Wrapper ensures the team/CI uses the same selected Gradle distribution.
- `build/` is generated when running tasks; do **not** commit build outputs.
- The plugin descriptor will be generated under `build/`/JAR during the build; there is no need to place it manually in `src/main/resources`.

**Plugin ID used in this lesson:** `dev.acme.greeting`.

**Implementation class:** `dev.acme.greeting.GreetingPlugin`.

**Registered task:** `writeGreeting`.

**Extension:** `greeting`, property `recipient`.

**Expected task output:** `build/generated/greeting/message.txt`.

Each name has its own role. Do not confuse the plugin ID `dev.acme.greeting` with the Maven `group`, the root project name `greeting-plugin`, or the task name `writeGreeting`.

## 4. `settings.gradle` and `build.gradle` of the plugin project

### 4.1. `settings.gradle`

~~~groovy
rootProject.name = 'greeting-plugin'
~~~

This is the project name, which affects the default name of the plugin implementation JAR and the Maven artifactId if published. It does not determine the plugin ID in `plugins { id ... }`.

### 4.2. `build.gradle` — full runnable file

~~~groovy
plugins {
    id 'java-gradle-plugin'
}

group = 'dev.acme'
version = '1.0.0'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.4'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.11.4'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}

gradlePlugin {
    plugins {
        register('greeting') {
            id = 'dev.acme.greeting'
            implementationClass = 'dev.acme.greeting.GreetingPlugin'
        }
    }
}
~~~

**Explanation of each block:**

1. `id 'java-gradle-plugin'` is Gradle's core plugin for **plugin-authoring projects**. It automatically applies `java-library` and adds the Gradle API dependency, so there is no need to repeat `id 'java-library'` or `implementation gradleApi()` in the lab.
2. `group` and `version` describe the implementation artifact if published to Maven later.
3. `java.toolchain.languageVersion=17` selects the Java 17 compiler for plugin code. This **does not force** every consumer Java project to compile with Java 17; it only sets the toolchain for the **plugin project**.
4. `mavenCentral()` is used to resolve **JUnit Jupiter/JUnit Platform** test dependencies. It is not where the plugin is automatically published.
5. `testImplementation junit-jupiter` provides the JUnit 5 API/engine; `testRuntimeOnly junit-platform-launcher` runs tests on JUnit Platform.
6. `useJUnitPlatform()` configures the Gradle Test task to use JUnit Platform.
7. `gradlePlugin.plugins.register('greeting')` is the **plugin declaration name in the Gradle build model**, not the ID seen by consumers. It can differ from the actual ID.
8. `id = 'dev.acme.greeting'` is the actual ID used in `plugins { id 'dev.acme.greeting' }`.
9. `implementationClass` must be the **fully qualified Java class name**, which implements `Plugin<Project>` and can be loaded/instantiated by Gradle.
10. `java-gradle-plugin` supports TestKit, including plugin-under-test classpath metadata. Therefore, tests in the default `src/test/java` can use `GradleRunner.withPluginClasspath()` without manually building a plugin JAR and copying it into the fixture.

**About versions:** JUnit 5.11.4/launcher 1.11.4 are chosen as matching examples, not as a claim of being the latest. You need a Gradle Wrapper and JDK runtime compatible with the Gradle version used. A plugin JAR compiled targeting Java 17 will not load on an overly old JVM.

### 4.3. Does `java-gradle-plugin` automatically publish to the Plugin Portal?

**No.** Applying the plugin development plugin helps generate the JAR, descriptors, and publishing metadata when combined with other plugins, but it **does not automatically upload** to the Gradle Plugin Portal.

To release:
- Private Maven repository: also apply `maven-publish` and configure `publishing.repositories`; Gradle can automatically create implementation/marker publications.
- Gradle Plugin Portal: requires the **Plugin Publish Plugin** (`com.gradle.plugin-publish`), appropriate metadata/credentials, and the `publishPlugins` task per Portal mechanics.

The fact that the Gradle Plugin Development plugin supports publish metadata **does not** mean running `build` will upload artifacts.

## 5. Java 17 code: plugin, extension, and task following Gradle conventions

The lab separates three responsibilities:
- `GreetingPlugin` **registers** the extension/task and wires Providers.
- `GreetingExtension` holds **user configuration**.
- `GreetingTask` holds the **execution action** and declares inputs/outputs.
- `GreetingText` holds **pure Java logic** that can be compiled and tested independently.

Separating them this way avoids packing I/O, configuration, and string processing into a single `Plugin.apply` method.

### 5.1. `src/main/java/dev/acme/greeting/GreetingText.java`

~~~java
package dev.acme.greeting;

/** Pure Java formatting logic, independent of the Gradle API. */
public final class GreetingText {

    private GreetingText() {
    }

    public static String message(String recipient) {
        return "Hello, " + recipient + "!\n";
    }

    public static void main(String[] args) {
        String recipient = args.length == 0 ? "Gradle" : args[0];
        System.out.print(message(recipient));
    }
}
~~~

**This is a standalone Java 17 class** that does not import the Gradle API. You can verify the logic with `javac`/`java` even before building the plugin:

~~~bash
javac -encoding UTF-8 --release 17 -d standalone-out src/main/java/dev/acme/greeting/GreetingText.java
java -cp standalone-out dev.acme.greeting.GreetingText Team
~~~

**Exact stdout:**

~~~text
Hello, Team!
~~~

If no argument is passed:

~~~bash
java -cp standalone-out dev.acme.greeting.GreetingText
~~~

Stdout:

~~~text
Hello, Gradle!
~~~

**Important:** these two commands **only prove the Java utility works**, not that the plugin ID/descriptors/Gradle task wiring are correct. The plugin still needs the `gradlePlugin` setup and functional tests in the later sections. Java code in a plugin project typically depends on the Gradle API, so you **cannot** run `javac GreetingPlugin.java` standalone with only the JDK classpath.

### 5.2. `src/main/java/dev/acme/greeting/GreetingExtension.java`

~~~java
package dev.acme.greeting;

import org.gradle.api.provider.Property;

/** User-facing configuration for the greeting plugin. */
public abstract class GreetingExtension {

    public abstract Property<String> getRecipient();
}
~~~

This is a **Gradle-managed abstract type**:
- The Property is provided through the Gradle object model when the plugin creates the extension via `project.getExtensions().create(...)`.
- `Property<String>` is lazy and can accept either a direct value or a `Provider<String>`.
- There is no need to call `new GreetingExtension()` or allocate a concrete field manually.
- The extension does not need to know about `Project` and performs no file I/O.

Users configure it via the Groovy DSL:

~~~groovy
greeting {
    recipient.set('Team')
}
~~~

This is a consumer snippet. When `recipient` is not configured, the plugin uses the default `Gradle`.

### 5.3. `src/main/java/dev/acme/greeting/GreetingTask.java`

~~~java
package dev.acme.greeting;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import org.gradle.api.DefaultTask;
import org.gradle.api.file.RegularFileProperty;
import org.gradle.api.provider.Property;
import org.gradle.api.tasks.Input;
import org.gradle.api.tasks.OutputFile;
import org.gradle.api.tasks.TaskAction;

/** Writes exactly one deterministic UTF-8 output file. */
public abstract class GreetingTask extends DefaultTask {

    @Input
    public abstract Property<String> getRecipient();

    @OutputFile
    public abstract RegularFileProperty getOutputFile();

    @TaskAction
    public void writeGreeting() throws IOException {
        Path path = getOutputFile().get().getAsFile().toPath();

        Files.createDirectories(path.getParent());
        Files.writeString(
            path,
            GreetingText.message(getRecipient().get()),
            StandardCharsets.UTF_8
        );
    }
}
~~~

**Why design the task this way?**

- `GreetingTask extends DefaultTask`: a typed Gradle task that can be registered via `tasks.register`.
- `@Input Property<String>`: Gradle knows the recipient value affects the output. When the user changes `Team` to `Dev`, the task must re-run to update the file.
- `@OutputFile RegularFileProperty`: Gradle knows the exact output file to track up-to-date status and producer-consumer relationships.
- `@TaskAction`: file I/O occurs only during the **execution phase**, not during project configuration.
- `Files.createDirectories`: creates the parent directory when the task runs.
- `Files.writeString(..., StandardCharsets.UTF_8)`: explicit encoding, independent of the system default charset.
- Pure Java `GreetingText.message(...)` isolates logic for easier testing.
- Does not use `new File("C:\\Users\\...")`, `System.getProperty("user.dir")`, or a developer's absolute path.
- Does not write files into `src/main/java`, `src/main/resources`, or a directory shared across multiple projects.

The task action uses only the declared property values; it does not capture `Project` or access `project.getExtensions()` during execution, making the structure better suited for the configuration cache.

**Do not automatically add `@CacheableTask` just because `@Input` and `@OutputFile` are present.** Caching is a decision about determinism/relocatability, side effects, and correctness. This task has simple output, but in real plugins you must evaluate all inputs/tool versions before opting into the build cache.

### 5.4. `src/main/java/dev/acme/greeting/GreetingPlugin.java`

~~~java
package dev.acme.greeting;

import org.gradle.api.Plugin;
import org.gradle.api.Project;

/** Registers the extension and the task without doing work in apply(). */
public final class GreetingPlugin implements Plugin<Project> {

    @Override
    public void apply(Project project) {
        GreetingExtension extension = project.getExtensions().create(
            "greeting",
            GreetingExtension.class
        );

        extension.getRecipient().convention("Gradle");

        project.getTasks().register(
            "writeGreeting",
            GreetingTask.class,
            task -> {
                task.setGroup("documentation");
                task.setDescription("Writes a UTF-8 greeting text file");

                task.getRecipient().convention(
                    extension.getRecipient()
                );

                task.getOutputFile().convention(
                    project.getLayout()
                        .getBuildDirectory()
                        .file("generated/greeting/message.txt")
                );
            }
        );
    }
}
~~~

**Explanation:**

1. `Plugin<Project>` is the Gradle interface used to apply a plugin to a project.
2. `apply(Project)` is called during the **configuration phase**, so it only registers objects/configuration and writes no files.
3. `extensions.create("greeting", GreetingExtension.class)` creates an extension that consumers can configure.
4. `getRecipient().convention("Gradle")` provides a default while allowing consumers to override via `.set(...)`.
5. `tasks.register(...)` performs **lazy task registration**, avoiding configuring or executing the task immediately when the plugin is applied.
6. `task.getRecipient().convention(extension.getRecipient())` wires the task input to the extension Property via the provider API instead of snapshotting a value prematurely.
7. `project.getLayout().getBuildDirectory().file(...)` creates a file provider under `build/` of **the project applying the plugin**, not under the root plugin producer or a developer's machine.
8. `setGroup`/`setDescription` makes it display clearly in `./gradlew tasks --all`.

**Why not write `project.getTasks().create("writeGreeting")` with `doLast` directly?** That style is hard to share types for, harder to test, and can configure eagerly. A task type with managed properties supports Gradle lifecycle/up-to-date tracking much more cleanly.

### 5.5. Passing configuration values while staying lazy

When a consumer configures:

~~~groovy
greeting {
    recipient.set('Team')
}
~~~

The `writeGreeting` task receives `Team` at execution time. If not configured, it receives `Gradle`. The plugin does not need to call `extension.getRecipient().get()` inside `apply` to fetch the value early; doing so could break overriding or read the provider before the appropriate time.

## 6. Building the plugin and inspecting the descriptor/JAR

From the `greeting-plugin` root:

~~~bash
./gradlew clean build
./gradlew validatePlugins
./gradlew tasks --all
~~~

With a compatible Gradle Wrapper and JDK 17, the build compiles the Java plugin classes and runs the JUnit/TestKit tests. JUnit Jupiter dependencies need to be resolved from Maven Central or a cache.

**Typical tasks added by `java-gradle-plugin`:**

| Task | Role |
| --- | --- |
| `pluginDescriptors` | Generates plugin descriptor resources from `gradlePlugin.plugins` declarations |
| `validatePlugins` | Checks the public API of custom tasks/artifact transforms, property annotations, and validation issues |
| `pluginUnderTestMetadata` | Generates classpath metadata for TestKit/plugin-under-test |
| `compileJava` | Compiles the plugin implementation and Java tasks/extensions |
| `jar` | Packages classes and plugin descriptors into a binary JAR |
| `test` | Runs JUnit tests; in this lab includes the GradleRunner functional test |
| `check` | Verification lifecycle task, including tests and checks wired by plugins |

Run:

~~~bash
jar tf build/libs/greeting-plugin-1.0.0.jar
~~~

Look for the key entries:

~~~text
dev/acme/greeting/GreetingPlugin.class
dev/acme/greeting/GreetingExtension.class
dev/acme/greeting/GreetingTask.class
dev/acme/greeting/GreetingText.class
META-INF/gradle-plugins/dev.acme.greeting.properties
~~~

Inspect the descriptor inside the JAR using an archive tool or `jar xf` into **a temporary inspection directory** (do not extract indiscriminately into the source root). The generated content follows the convention:

~~~properties
implementation-class=dev.acme.greeting.GreetingPlugin
~~~

**Exact descriptor path bound to the plugin ID:** `META-INF/gradle-plugins/dev.acme.greeting.properties`.

If the descriptor file is missing, check:
- Is there actually a plugin declaration in `gradlePlugin.plugins`?
- Is `id` exactly `dev.acme.greeting`?
- Does `implementationClass` match the package/class?
- Did the Java class compile into a class file inside the JAR?
- Did the `pluginDescriptors` task run and get packaged as a resource?
- Did you accidentally create a manual descriptor conflicting with the generated descriptor?

**Do not confuse:** `pluginDescriptors` generates the file for Gradle to **load the plugin from the JAR**, whereas the **plugin marker artifact** is Maven/Ivy metadata used when consumers look up a plugin via `plugins {}` from a repository.

## 7. Functional testing with JUnit 5 + Gradle TestKit

### 7.1. Why are pure unit tests not enough?

A unit test for `GreetingText.message` proves string formatting is correct, but it does not prove:
- Whether `plugins { id 'dev.acme.greeting' }` resolves the plugin ID.
- Whether `Plugin.apply` creates the extension/task.
- Whether task input/output annotations are valid.
- Whether the file is created at the right path with the right bytes.
- Whether a consumer can override the extension property.

Gradle **TestKit** solves this with `GradleRunner`, running a **real Gradle build** in an isolated fixture project from a JUnit test. TestKit uses the Tooling API, can construct the task graph, and checks `TaskOutcome`/file outputs.

### 7.2. Why is `withPluginClasspath()` necessary?

GradleRunner executes a separate build and does not automatically see the JUnit JVM's classpath. `withPluginClasspath()` puts the plugin-under-test code and dependencies onto the classpath so the fixture can apply the plugin via `plugins {}`.

When using `java-gradle-plugin` and the default `src/test/java` source set, Gradle automatically creates `pluginUnderTestMetadata` and supplies plugin classpath metadata to TestKit. You simply call:

~~~java
GradleRunner.create()
    .withProjectDir(projectDir.toFile())
    .withArguments("writeGreeting", "--stacktrace")
    .withPluginClasspath()
    .build();
~~~

**Crucial:** automatic plugin classpath injection via this mechanism works when the fixture applies the plugin through the **`plugins {}` DSL**; do not assume every legacy `apply plugin:` mechanism will be resolved automatically. Do not use `testImplementation files('build/libs/...')` manually as a permanent "workaround".

### 7.3. `src/test/java/dev/acme/greeting/GreetingPluginFunctionalTest.java`

~~~java
package dev.acme.greeting;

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
    void defaultRecipientWritesExpectedFile() throws IOException {
        createFixture(
            "plugins { id 'dev.acme.greeting' }\n"
        );

        BuildResult result = runGreeting();

        assertNotNull(result.task(":writeGreeting"));
        assertEquals(
            TaskOutcome.SUCCESS,
            result.task(":writeGreeting").getOutcome()
        );

        Path generatedFile = projectDir.resolve(
            "build/generated/greeting/message.txt"
        );
        assertEquals(
            "Hello, Gradle!\n",
            Files.readString(generatedFile, StandardCharsets.UTF_8)
        );
    }

    @Test
    void configuredRecipientOverridesDefault() throws IOException {
        createFixture(
            "plugins { id 'dev.acme.greeting' }\n"
                + "greeting { recipient.set('Team') }\n"
        );

        BuildResult result = runGreeting();

        assertNotNull(result.task(":writeGreeting"));
        assertEquals(
            TaskOutcome.SUCCESS,
            result.task(":writeGreeting").getOutcome()
        );

        Path generatedFile = projectDir.resolve(
            "build/generated/greeting/message.txt"
        );
        assertEquals(
            "Hello, Team!\n",
            Files.readString(generatedFile, StandardCharsets.UTF_8)
        );
    }

    private void createFixture(String buildScript) throws IOException {
        Files.writeString(
            projectDir.resolve("settings.gradle"),
            "rootProject.name = 'fixture'\n",
            StandardCharsets.UTF_8
        );
        Files.writeString(
            projectDir.resolve("build.gradle"),
            buildScript,
            StandardCharsets.UTF_8
        );
    }

    private BuildResult runGreeting() {
        return GradleRunner.create()
            .withProjectDir(projectDir.toFile())
            .withArguments("writeGreeting", "--stacktrace")
            .withPluginClasspath()
            .build();
    }
}
~~~

**Why is this a good functional test for the lab?**

- `@TempDir` creates an isolated fixture directory; the two tests do not write to a shared `build/`.
- The fixture `settings.gradle`/`build.gradle` is a real project applying the plugin by **plugin ID**.
- `withPluginClasspath()` provides plugin-under-test dependency resolution.
- `BuildResult.task(":writeGreeting").getOutcome()` confirms the Gradle task executed successfully.
- `Files.readString(...)` verifies the **exact UTF-8 content**, including the trailing newline.
- One test checks the default `Gradle`, and the other checks the user override `Team`.
- It does not assert the entire Gradle log, because Gradle messages vary across versions/OS/caching.

Run:

~~~bash
./gradlew test
./gradlew validatePlugins
./gradlew check
~~~

**Expected:** **two JUnit functional tests PASS**, and plugin property validation reports no errors for the lab's task type. TestKit launches real Gradle builds, so it can take longer than pure unit tests. Subsequent `test` runs may show `UP-TO-DATE` if inputs have not changed.

If you intentionally change the expected content to `"Hello, Other!\n"`, the JUnit test will FAIL. That is proof TestKit is verifying real behavior, not just that the plugin class compiles.

### 7.4. When do you need to run across multiple Gradle versions?

TestKit offers `GradleRunner.withGradleVersion("...")` and Gradle distribution selection to test compatibility. However:
- You must use Gradle versions compatible with Java 17/plugin bytecode.
- Older Gradle versions may not understand newer Java/Gradle APIs.
- TestKit and the Tooling API have compatibility bounds.
- A large CI version matrix takes time and downloads distributions.

You **do not need** `withGradleVersion(...)` in the lab when testing only with the current Gradle Wrapper. For commercial or public plugins, add a Gradle/JDK version matrix deliberately according to your compatibility matrix.

### 7.5. Using a separate functional test source set

Larger projects may separate:
- `src/test/java` for unit tests.
- `src/functionalTest/java` for GradleRunner tests.

In that case, you must configure `jvm-test-suite`/a custom source set, add appropriate JUnit/TestKit dependencies, and tell the Gradle Plugin Development plugin:

~~~groovy
gradlePlugin {
    testSourceSets(sourceSets.functionalTest)
}
~~~

This is an **advanced snippet**, valid only when `sourceSets.functionalTest` is already defined. Otherwise, it will error. The lab **does not need** this section because it uses the default `src/test/java` and Gradle configures the TestKit classpath automatically.

## 8. Consumer applying an unpublished plugin via an included build

### 8.1. Why is publishing beforehand not needed?

During development, a Gradle composite/included build lets a consumer use plugin source directly from the workspace. For a plugin ID declared in the `plugins {}` DSL, the reliable way is configuring **`pluginManagement.includeBuild`** in the consumer's `settings.gradle`.

### 8.2. `consumer/settings.gradle`

~~~groovy
pluginManagement {
    includeBuild('..')
}

rootProject.name = 'greeting-consumer'
~~~

Because `consumer` resides **inside** the `greeting-plugin` directory, the path `'..'` points to the parent plugin project. `includeBuild` inside `pluginManagement` registers the plugin-producing build so Gradle resolution can find the plugin ID.

**Do not use an absolute path** such as `C:/Users/Alice/projects/greeting-plugin`, as that breaks the project on CI and teammates' machines. If consumer and plugin are two sibling directories, the path would be `'../greeting-plugin'`. Paths are always resolved relative to the settings directory containing `settings.gradle`.

### 8.3. `consumer/build.gradle`

~~~groovy
plugins {
    id 'dev.acme.greeting'
}

greeting {
    recipient.set('Team')
}
~~~

The consumer does not declare `version '1.0.0'` because the plugin comes from an **included build**, not a published plugin marker artifact in an external repository.

### 8.4. Running the consumer

From the plugin root on Linux/macOS:

~~~bash
cd consumer
../gradlew writeGreeting --quiet
cat build/generated/greeting/message.txt
~~~

Stdout of `cat`:

~~~text
Hello, Team!
~~~

Running `writeGreeting --quiet` may print nothing if the task does not log on its own; **the output file is the result**, not the Gradle console log. You can inspect task status:

~~~bash
../gradlew tasks --all
../gradlew writeGreeting --info
../gradlew writeGreeting --configuration-cache
~~~

`--configuration-cache` is used to **test** compatibility with the current Gradle version, not a guarantee that every custom plugin is configuration-cache safe merely because it uses `tasks.register`.

On Windows PowerShell, from the plugin root:

~~~powershell
Set-Location consumer
..\gradlew.bat writeGreeting --quiet
Get-Content 'build/generated/greeting/message.txt'
~~~

Output text:

~~~text
Hello, Team!
~~~

**Important:** these are two distinct Gradle builds (the plugin build and the consumer build), not a `:consumer` subproject. `consumer/settings.gradle` is a separate build root; `includeBuild('..')` only registers the plugin build to resolve the plugin ID.

### 8.5. Benefits of an included build

- Uses the latest plugin source directly in the workspace.
- No need to upload artifacts or overwrite Maven Local.
- Consumer applies the plugin with the exact `plugins {}` syntax.
- Gradle can build the plugin implementation before applying it in the consumer.
- Reduces the risk of debugging the wrong plugin version from a Gradle cache/repository.

If the plugin build has external dependencies, the plugin project must still declare its own repositories/dependencies; **included builds do not automatically share all repository/project configurations** with the consumer.

## 9. Plugin descriptor vs. Plugin Marker Artifact

This is a common point of confusion in plugin development.

### 9.1. Descriptor inside the JAR

Path:

~~~text
META-INF/gradle-plugins/dev.acme.greeting.properties
~~~

Typical content:

~~~properties
implementation-class=dev.acme.greeting.GreetingPlugin
~~~

The descriptor answers: **"When this plugin ID is present on the plugin classpath, which class executes `Plugin.apply`?"**

`java-gradle-plugin` generates the descriptor from `gradlePlugin.plugins`. Even if the plugin ID differs from the implementation class package, the descriptor remains valid as long as the mapping is accurate.

### 9.2. Marker artifact in a Maven repository

When a plugin is published via Maven and a consumer uses:

~~~groovy
plugins {
    id 'dev.acme.greeting' version '1.0.0'
}
~~~

Gradle plugin resolution typically looks for a **marker module** with coordinates:

~~~text
dev.acme.greeting:dev.acme.greeting.gradle.plugin:1.0.0
~~~

The marker POM points to the actual **implementation artifact**, for example:

~~~text
dev.acme:greeting-plugin:1.0.0
~~~

These are **two Maven modules with different functions**:
- The implementation module provides the actual JAR containing plugin classes/descriptors/dependencies.
- The marker module lets the plugin DSL map an ID + version to the implementation module.

**A plugin marker is not another copy of the JAR containing bytecode.** If you manually publish only the implementation JAR without publishing the marker, consumers can hit `Plugin ... was not found` even though the implementation artifact is in the Maven repo.

## 10. Using `maven-publish` to create implementation and marker publications

Add `id 'maven-publish'` to the **plugin project** when you want to publish to a Maven repository. This is an **extended variant** of `build.gradle` from section 4; do not copy two `plugins {}` blocks into the same file.

~~~groovy
plugins {
    id 'java-gradle-plugin'
    id 'maven-publish'
}

group = 'dev.acme'
version = '1.0.0'

gradlePlugin {
    plugins {
        register('greeting') {
            id = 'dev.acme.greeting'
            implementationClass = 'dev.acme.greeting.GreetingPlugin'
        }
    }
}

publishing {
    repositories {
        maven {
            name = 'localPluginRepo'
            url = layout.buildDirectory.dir('plugin-repo')
        }
    }
}
~~~

This is a **publishing snippet**; when applying it to the lab, keep the Java toolchain/repositories/JUnit dependencies/test config from section 4. `java-gradle-plugin` combined with `maven-publish` automatically creates Maven publications (when `automatedPublishing` is not disabled), for example:

- `pluginMaven`: implementation JAR/module.
- `greetingPluginMarkerMaven`: marker publication corresponding to the declaration name `greeting`.

Publication task names are based on publication and repository names. Verify in practice:

~~~bash
./gradlew tasks --all
./gradlew publish
~~~

With `build/plugin-repo` as the sole target, `publish` in this example only creates a local Maven folder and sends nothing over the Internet.

**Be careful:** `publish` in a real project can upload to **every configured publishing repository**. Do not run it indiscriminately if Nexus/Artifactory or a public repository is already configured.

### 10.1. Consumer using the Maven marker instead of an included build

After publishing to `build/plugin-repo`, you can replace **the entire `consumer/settings.gradle`** with:

~~~groovy
pluginManagement {
    repositories {
        maven {
            url = uri('../build/plugin-repo')
        }
        gradlePluginPortal()
    }
}

rootProject.name = 'greeting-consumer'
~~~

`consumer/build.gradle` becomes:

~~~groovy
plugins {
    id 'dev.acme.greeting' version '1.0.0'
}

greeting {
    recipient.set('Team')
}
~~~

Run the consumer:

~~~bash
cd consumer
../gradlew writeGreeting
~~~

It will locate the marker/implementation module via the declared Maven file repository. **This is an alternative mode** to the lab's `pluginManagement.includeBuild('..')`, not a requirement to apply both sources simultaneously. If the consumer still has `includeBuild('..')`, it may pick up the plugin source instead of the newly published artifact, making the publication test inaccurate.

### 10.2. Publishing to the Gradle Plugin Portal

To make a public plugin discoverable on the Gradle Plugin Portal, you need the **Plugin Publish Plugin** and Portal account/credentials/metadata setup. A new build can use the external plugin:

~~~groovy
plugins {
    id 'com.gradle.plugin-publish' version '2.2.1'
}
~~~

The version above is an **example that has existed on the Gradle Plugin Portal**, not necessarily the latest version for every environment. In current versions, the Plugin Publish Plugin automatically applies the Java Gradle Plugin Development plugin and the Maven Publish plugin. You must declare the plugin ID, implementation class, and Portal metadata such as display name, description, URL/SCM/tags as required.

Command to validate publication without uploading:

~~~bash
./gradlew publishPlugins --validate-only
~~~

Actual upload command:

~~~bash
./gradlew publishPlugins
~~~

**Do not run the upload task without your organization's authorization/credentials.** Plugin Portal publication differs from `maven-publish` into a private Maven repo. Do not assume having a Maven marker means the plugin is automatically approved on the Portal.

## 11. Safe plugin API and implementation details

### 11.1. Do not write outputs inside `apply(Project)`

**Wrong:**

~~~java
@Override
public void apply(Project project) {
    Path file = project.getLayout().getBuildDirectory()
        .file("generated/greeting/message.txt")
        .get().getAsFile().toPath();

    // Lifecycle violation: creates the file during the configuration phase.
    Files.writeString(file, "Hello!\n");
}
~~~

This is an **illustrative anti-pattern**, not a compilable file as it omits exception handling/imports. It causes a side effect during project configuration, even when the user only runs `help`, `tasks`, or an unrelated task.

**Right:** `apply` registers the task; `@TaskAction` performs the I/O, and the output file is declared in a `RegularFileProperty` annotated with `@OutputFile`.

### 11.2. Do not configure tasks eagerly when unnecessary

**Worse:**

~~~java
project.getTasks().create("writeGreeting", GreetingTask.class);
~~~

**Better:**

~~~java
project.getTasks().register("writeGreeting", GreetingTask.class);
~~~

`register` returns a TaskProvider, deferring configuration if the task is not needed. For plugins with many tasks, task configuration avoidance reduces overhead for builds that do not run that task.

### 11.3. Managed properties and the Provider API

Gradle properties `Property<T>`, `RegularFileProperty`, `DirectoryProperty`, and `ConfigurableFileCollection` support:
- Wiring inputs/outputs/dependencies.
- Lazy evaluation and conventions.
- User overrides.
- Task up-to-date checks.
- Gradle configuration cache compatibility when no unsupported state is captured.

**Note:** `Provider` does not automatically make arbitrary data safe. If a provider reads the network/time/environment or a file without declaring proper task inputs, the output can be non-deterministic. For secrets, avoid printing provider values in logs.

### 11.4. Decouple plugin configuration from project-specific assumptions

A plugin should not:
- Assume every project has the Java plugin.
- Mutate `rootProject.buildDir`.
- Read mutable task state from another project.
- Force-apply heavyweight plugins if the user does not want them.
- Mix `System.getenv("HOME")` with local absolute paths.
- Assume every module has `src/main/java`.

If a plugin **needs the Java plugin**, you can use:

~~~java
project.getPluginManager().withPlugin("java", applied -> {
    // Configurations only relevant when Java plugin is present.
});
~~~

This is an **illustrative snippet**, not a standalone Java source file. `withPlugin` reacts when another plugin appears, instead of eagerly calling `project.getExtensions().getByType(JavaPluginExtension.class)` before the Java plugin is applied.

### 11.5. Task validation annotations

A custom task should declare:
- `@Input` for scalar values (e.g., recipient).
- `@InputFile`/`@InputFiles` for file inputs.
- `@InputDirectory` for directory inputs, paired with `@PathSensitive` where appropriate.
- `@OutputFile`/`@OutputDirectory` for created files/directories.
- `@Internal` only for properties that truly do not affect outputs.
- `@Optional` when an input may not be provided.
- `@Nested` for nested beans containing input properties.

Gradle's `validatePlugins` can catch missing annotations, incompatible task property types, or validation problems. However, **PASS does not prove the plugin business logic is right**; TestKit/functional tests are still required.

## 12. Gradle API classpath, dependencies, and Java compatibility

### 12.1. `gradleApi()` and `gradleTestKit()`

Gradle provides dependency helper methods:
- `gradleApi()`: public API classes of the Gradle build runtime.
- `gradleTestKit()`: GradleRunner/TestKit tools for functional tests.
- `localGroovy()`: Groovy libraries bundled with Gradle, if Groovy build logic is genuinely needed.

`java-gradle-plugin` automatically configures the Gradle API for plugin compilation and the TestKit classpath for default tests. Adding `implementation gradleApi()`/`testImplementation gradleTestKit()` to the lab is usually unnecessary; repeating them can mislead readers into thinking the Gradle API is a third-party dependency whose version must be specified separately.

If you switch to a custom functional test source set, you must inspect the TestKit classpath metadata and actual test source set configuration, where declaring those dependencies manually may be necessary.

### 12.2. Do not arbitrarily bundle the Gradle runtime

A plugin binary JAR should not embed the entire Gradle API implementation or dependencies already supplied by the Gradle runtime, causing classloader conflicts. Use the compile-time Gradle API dependency via the plugin development model.

For external libraries needed by the plugin:
- Declare proper `implementation` or appropriate dependency scopes.
- Pin/align versions when releasing shared plugins.
- Consider conflicts with other plugins/classloaders.
- Use shading/relocation when genuinely justified, rather than mixing dependencies carelessly.
- Do not read or print credentials in plugin execution logs.

### 12.3. Plugin toolchain vs. consumer toolchain

A plugin written and compiled with Java 17 means the plugin class files have Java 17 bytecode. To **load the plugin class**, the Gradle daemon JVM must run a Java version that supports that bytecode. Meanwhile, a consumer project can compile a Java library targeting a different version via an appropriate Java toolchain.

Do not assume a plugin supports only Gradle 9 or all of Gradle 7/8/9. API/plugin compatibility must be tested against the **Gradle compatibility matrix** and developer-supported JDK runtimes. On older Gradle versions, APIs such as managed properties, task providers, or plugin marker behavior may differ.

## 13. Organizing plugins for multi-module use

There are two distinct scenarios:

### 13.1. Build logic used within a single repository

Use a standalone `build-logic` build and add:

~~~groovy
pluginManagement {
    includeBuild('build-logic')
}
~~~

to the consuming build's **`settings.gradle`**. This model works very well for internal conventions, is testable, and requires no Maven artifact release on every edit. The `build-logic` build has its own `settings.gradle`/`build.gradle` and plugin sources.

**Do not confuse** `includeBuild(...)` with `include 'module'`:
- `include 'core'` creates a subproject within the same build.
- `includeBuild('build-logic')` joins a **composite build**, keeping the included build's project/build configuration independent.

### 13.2. Plugins shared across multiple repositories/teams

A standalone binary plugin can be published to a private Maven repository or the Gradle Plugin Portal. Consumers:
- Use `plugins { id 'dev.acme.greeting' version '1.0.0' }`.
- Declare the plugin repository in `pluginManagement.repositories` if not using the Portal.
- Upgrade plugin versions in a planned manner.
- Run tests/compatibility matrix when upgrading the plugin.

Do not write `apply from: '../../../shared.gradle'` across repositories when you need centralized version/dependency/compatibility management.

### 13.3. One plugin project can declare multiple plugin IDs

In `gradlePlugin.plugins`, you can declare multiple entries, each with its own ID/implementationClass. One implementation JAR can contain multiple plugin classes; Maven publishing can generate a **separate marker artifact for each ID**.

Do not confuse "a declaration name" with a Java package. IDs must be sufficiently unique and placed under a namespace controlled by the organization, avoiding collisions with core/community plugins.

## 14. Testing modes and CI

| Test level | Tool | What does it verify? |
| --- | --- | --- |
| Pure Java unit test | JUnit 5 | Logic such as `GreetingText.message` |
| Plugin configuration unit test | ProjectBuilder or mocks where appropriate | Basic extension/task registration |
| Functional test | Gradle TestKit `GradleRunner` | Fixture build applying plugin ID, running task, checking output |
| Integration/compatibility | GradleRunner across versions/JDKs | API/DSL/runtime compatibility |
| Plugin validation | `validatePlugins` | Input/output annotations and public work item types |
| Consumer smoke test | Included build or published marker | Real plugin resolution and usage |

In the lab, two functional tests suffice to demonstrate default/configured behavior. For production plugins, you should also add:
- Input change → task reruns, file updates properly.
- Input unchanged → task can be `UP-TO-DATE` per Gradle semantics.
- Deleted output file → task reruns and recreates the file.
- Different user-set output directory → task honors the provider.
- `--configuration-cache` first and second runs.
- Multi-project: applying the plugin to two projects creates two separate output paths.
- Failure paths: invalid/missing inputs produce clear messages.
- Compatibility with the organization's committed Gradle/JDK versions.
- No modification to source files when running only `help` or `tasks`.

### 14.1. Testing the configuration cache

In the consumer:

~~~bash
../gradlew writeGreeting --configuration-cache
../gradlew writeGreeting --configuration-cache
~~~

Observe whether Gradle reuses the configuration cache on the second run and whether the output file remains correct. Keeping `Project` in the configuration phase and using only managed task properties during execution, as the lab plugin does, is the recommended pattern; however, compatibility still depends on Gradle/tool versions and all code from other plugins in the build.

### 14.2. Example CI

A CI pipeline might look like:

~~~yaml
name: Gradle plugin verification

on: [push, pull_request]

jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'
      - name: Validate and test plugin
        run: ./gradlew clean check validatePlugins
      - name: Inspect plugin archive
        run: jar tf build/libs/greeting-plugin-1.0.0.jar
~~~

**This is a CI template**, not a mandate to use GitHub. In production CI, pin/review action versions and grant least-privilege permissions per security policy. Do not run `publishPlugins` automatically on untrusted Pull Requests.

### 14.3. Distinguishing build vs. release pipelines

**Verification:**
- Compile plugin classes.
- Run `validatePlugins`.
- Run TestKit/JUnit tests.
- Inspect JAR descriptors.
- Test compatibility/configuration cache as needed.

**Release:**
- Choose accurate versions/tags.
- Build binary/plugin marker artifacts.
- Verify POM/license/SCM metadata and artifact integrity.
- Upload only from trusted contexts with credentials.
- Never overwrite immutable release versions.
- Publish compatibility/release notes for consumers.

The `./gradlew build` task is not `publishPlugins`.

## 15. Practical pitfalls and root causes

### 15.1. Plugin ID is not the class name

If a consumer declares:

~~~groovy
plugins {
    id 'dev.acme.greeting'
}
~~~

Gradle resolution needs:
- An included plugin build, or a plugin marker in configured plugin repositories.
- A descriptor mapping the ID to the implementation class inside the JAR.
- The class `dev.acme.greeting.GreetingPlugin` actually present in the JAR and implementing `Plugin<Project>`.

If the ID in `gradlePlugin` is `dev.acme.greeter` while the consumer uses `dev.acme.greeting`, Gradle will report plugin not found even if the class compiles cleanly.

### 15.2. `Plugin.apply` only registers; the task action does the work

Do not invoke external processes/network/file writes inside `apply` if it is genuinely task work. When a consumer runs `help`, Gradle still configures the build, but it should not alter source or generated files. Separate inputs/outputs and use `@TaskAction`.

### 15.3. Avoid reading `Property.get()` too early

An extension has a default `Gradle`, which the consumer overrides to `Team`. If the plugin calls `get()` inside `apply` to snapshot the value before the consumer configures the DSL, the task may always use the default. Wire the task property to the provider:

~~~java
task.getRecipient().convention(extension.getRecipient());
~~~

so the task reads the value after configuration is complete.

### 15.4. Conflicting `gradlePlugin.plugins` and manual descriptors

If you manually create `META-INF/gradle-plugins/dev.acme.greeting.properties` while also letting the plugin development plugin generate the descriptor:
- It can create a duplicate resource entry.
- The manual file may point to an outdated class.
- Inspecting the descriptor in the JAR makes it hard to tell which copy is used.

Choose only one mechanism. For this lab, use `gradlePlugin.plugins` as the single source of truth.

### 15.5. TestKit cannot find the plugin

Common causes:
- Missing `withPluginClasspath()`.
- The plugin project did not apply `java-gradle-plugin`.
- Functional tests are in a custom source set without `gradlePlugin.testSourceSets(...)`.
- The fixture does not apply the plugin via the `plugins {}` DSL.
- Wrong plugin ID/implementation class.
- The test fixture `build.gradle` has a syntax error rather than a bug in plugin code.

Do not blindly inject the implementation JAR into the classpath; diagnose the missing plugin-under-test metadata/classpath first.

### 15.6. `validatePlugins` reports missing task property annotations

When adding `getInputFile()`/`getTargetDirectory()` without `@InputFile`/`@OutputDirectory`, Gradle may report a validation issue. Do not slap `@Internal` on every property just to make the build "PASS"; declare the true input/output semantics so caching and incremental behavior remain valid.

### 15.7. Plugin marker missing in the Maven repo

If you publish only the `pluginMaven` implementation JAR, Gradle's `plugins { id ... version ... }` may fail to resolve. You must enable automated marker publications or deliberately configure a plugin resolution strategy. With `java-gradle-plugin + maven-publish`, Gradle generates markers from plugin declarations when `automatedPublishing` is enabled.

### 15.8. Plugin compiled for Java 17 on an older Gradle runtime

A Java 17 plugin JAR has class file version 61. If Gradle runs on JVM 11 or 8, you may hit `UnsupportedClassVersionError`. Fix Gradle runtime/JDK compatibility or choose a lower compile target if the API/plugin logic supports it; do not confuse this with the consumer source's Java toolchain.

### 15.9. Plugin code relying on internal Gradle APIs

Do not import classes from `org.gradle.api.internal` or `org.gradle.internal` just because they appear on the classpath. Internal APIs carry no compatibility guarantees like public APIs and can break on Gradle upgrades. Prefer public interfaces, managed properties, the Worker API, and officially documented extension points.

### 15.10. Plugin mutating other modules

A `Plugin<Project>` applied to `:app` should not directly configure `project(':core')` via mutable state. If shared conventions are needed, apply the same plugin individually to each module; if data is needed, declare a project dependency/variant rather than directly accessing output paths.

## 16. Troubleshooting table

| Symptom | Possible cause | Action |
| --- | --- | --- |
| `Plugin ... not found` | Missing included build/plugin marker, wrong ID | Check `settings.gradle pluginManagement`/ID/repository |
| `UnknownPluginException` in TestKit fixture | Missing `withPluginClasspath` or metadata | Check `java-gradle-plugin` and source sets |
| `Cannot find symbol Plugin/Project` | Missing Gradle API compile classpath | Apply `java-gradle-plugin`, not just the Java plugin |
| `implementationClass not found` | Wrong package/class name or compile failure | Check path, `package`, and plugin declaration |
| Missing `META-INF/gradle-plugins` descriptor | No plugin declaration or misconfigured resource task | Run `pluginDescriptors` and `jar tf` |
| `validatePlugins` fails | Missing input/output annotations | Fix task managed properties/annotations |
| `Task writeGreeting not found` | Plugin not applied to the project | Check `plugins { id 'dev.acme.greeting' }` |
| Extension `greeting` not found | `apply` did not create extension, or another plugin shadowed the name | Check `extensions.create` and ID |
| Output file missing | Task did not run or output provider differs | Run `writeGreeting --info` and inspect output path |
| Output always `Hello, Gradle!` | `recipient` read too early / wiring omitted | Wire Task Property to the extension provider |
| Output needlessly regenerated every run | Wrong task inputs/outputs, nondeterministic action | Inspect annotations, task history/`--info` |
| TestKit fixture uses JUnit 5 but tests `NO-SOURCE` | Wrong source path/test framework setup | Check `src/test/java`, JUnit deps, `useJUnitPlatform()` |
| TestKit launch reports missing Gradle distribution | GradleRunner environment/network/caches | Check Wrapper/Tooling API/compatibility |
| `UnsupportedClassVersionError` | Plugin JAR targets higher Java than daemon JVM | Choose a compatible Gradle runtime JDK |
| Plugin Maven JAR exists but `plugins {}` fails to resolve | Missing plugin marker artifact | Enable marker publishing and `pluginManagement` repo |
| Consumer test uses plugin source instead of marker | `includeBuild` still present | Test Maven mode using independent settings |
| Plugin compilation uses a different dependency version than runtime | Plugin classpath conflict | Check dependencies, Java API, shading |
| Config cache reports errors | Task action captures `Project` or does file I/O at config time | Use Providers and execution-time work |
| Plugin code breaks after Gradle upgrade | Uses deprecated/internal Gradle APIs | Use public APIs, test compatibility matrix |
| `publishPlugins` gets 401 | Missing Portal credentials/permissions | Run only in trusted release CI |
| Build uploads accidentally | `publish`/`publishPlugins` invoked unintentionally | Separate verification and release jobs |

### 16.1. Quick debugging commands

~~~bash
./gradlew projects
./gradlew tasks --all
./gradlew compileJava --stacktrace
./gradlew pluginDescriptors --info
./gradlew validatePlugins --info
./gradlew test --info
./gradlew check
./gradlew jar
jar tf build/libs/greeting-plugin-1.0.0.jar
~~~

For the consumer:

~~~bash
../gradlew tasks --all
../gradlew writeGreeting --stacktrace
../gradlew writeGreeting --configuration-cache
~~~

Do not treat `--dry-run` as a functional test: `./gradlew writeGreeting --dry-run` only shows which tasks would run and produces no output file to verify.

## 17. Exercises with answers

### Exercise 1 — Plugin ID vs. class

**Question:** A consumer uses `id 'dev.acme.greeting'`. Must the implementation class be named `Greeting`?

**Answer:** No. `gradlePlugin.plugins` maps the ID to the fully qualified class `dev.acme.greeting.GreetingPlugin`. The declaration name `greeting` does not have to match the ID either.

### Exercise 2 — Declaring a plugin project

**Question:** Which core plugin reduces boilerplate when writing a Java Gradle Plugin?

**Answer:** `id 'java-gradle-plugin'`. It automatically applies the Java Library plugin, Gradle API dependency, plugin descriptors, plugin validation, and TestKit integration.

### Exercise 3 — Where does the source belong?

**Question:** With `package dev.acme.greeting`, where must `GreetingPlugin.java` reside according to Java conventions?

**Answer:** `src/main/java/dev/acme/greeting/GreetingPlugin.java`, containing `public final class GreetingPlugin implements Plugin<Project>`.

### Exercise 4 — When to write files?

**Question:** Should `Files.writeString` be called directly inside `Plugin.apply`?

**Answer:** No. `apply` only registers/configures. File I/O belongs in `@TaskAction` during execution, with the output declared via `@OutputFile`.

### Exercise 5 — Managed properties

**Question:** Why does the Task use `Property<String>` and `RegularFileProperty` instead of a hard-coded String path?

**Answer:** Gradle understands inputs/outputs and supports provider wiring, up-to-date checks, lazy evaluation, and the configuration cache when implemented properly.

### Exercise 6 — TestKit

**Question:** What does `withPluginClasspath()` do?

**Answer:** Injects the plugin-under-test into the GradleRunner fixture build so `plugins {}` can resolve the unpublished plugin.

### Exercise 7 — Default configuration

**Question:** If the consumer does not declare `greeting.recipient`, what is the output of `writeGreeting`?

**Answer:** The file contains exactly `Hello, Gradle!` followed by a single trailing newline character.

### Exercise 8 — Overriding configuration

**Question:** The consumer declares `greeting { recipient.set('Team') }`. What is the output file?

**Answer:** `Hello, Team!` with a final newline at `build/generated/greeting/message.txt`.

### Exercise 9 — Included build

**Question:** When using `pluginManagement { includeBuild('..') }` in the consumer, do you need to publish the plugin to Maven first?

**Answer:** No. Gradle builds the plugin from source on demand to resolve the ID.

### Exercise 10 — Plugin marker

**Question:** Is the plugin implementation artifact `dev.acme:greeting-plugin:1.0.0` enough for `plugins { id 'dev.acme.greeting' version '1.0.0' }`?

**Answer:** Not necessarily. The Plugins DSL normally requires the marker `dev.acme.greeting:dev.acme.greeting.gradle.plugin:1.0.0`, a resolution strategy, or an included plugin build. Java Gradle Plugin Development + Maven Publish can automatically generate the marker publication.

### Exercise 11 — Java compatibility

**Question:** The plugin project compiles targeting Java 17, but the consumer's Gradle daemon runs on Java 11. What can happen?

**Answer:** `UnsupportedClassVersionError` when loading the plugin class. The consumer code's toolchain does not immediately change the daemon JVM.

### Exercise 12 — `validatePlugins`

**Question:** A task writes an output file, but its getter lacks `@OutputFile`. What should you do?

**Answer:** Add the proper annotation to `RegularFileProperty`, declare the other inputs, and re-run `validatePlugins`; do not use `@Internal` to hide a real output.

### Exercise 13 — Test coverage

**Question:** Passing a `GreetingText.message` unit test proves the plugin ID and tasks are wired correctly, right?

**Answer:** Not yet. You need a GradleRunner functional test applying the plugin via `plugins {}` and actually running `writeGreeting`.

### Exercise 14 — Sharing build logic

**Question:** In a monorepo, should you copy the same plugin code into 20 `build.gradle` files or use an included build/convention plugin?

**Answer:** Use an included build or convention plugin to eliminate duplication and keep a single place to test logic. Across multiple repositories, publish a versioned binary plugin.

### Exercise 15 — End-to-end practice

1. Create the `greeting-plugin` project with all files from sections 3–5.
2. Run `./gradlew compileJava` and `./gradlew jar`.
3. Use `jar tf` to check the plugin classes and `META-INF/gradle-plugins/dev.acme.greeting.properties`.
4. Run `./gradlew validatePlugins` and fix any validation problems.
5. Run `./gradlew test` and verify both TestKit tests PASS.
6. Run the Java-only `GreetingText` with `javac`/`java` and verify stdout.
7. Create consumer `settings.gradle` with `pluginManagement.includeBuild('..')` and `build.gradle` applying the plugin ID.
8. Run `../gradlew writeGreeting` and verify the file and newline.
9. Change recipient `Team` to `Dev`, re-run; output must change to `Hello, Dev!`.
10. Run `--configuration-cache` twice to test the configuration cache.
11. Add `maven-publish` with a separate file-based Maven repository, publish, and verify both implementation + marker modules exist.
12. Test the consumer in Maven marker mode using settings without `includeBuild` and with `version '1.0.0'`.
13. Intentionally set an incorrect `implementationClass` in an experimental branch and observe `jar`/plugin resolution validation; revert before committing.
14. Check the Gradle daemon JDK and plugin bytecode level to understand compatibility.

**Success criteria:** You understand the structure of a Java Gradle plugin project, can declare an ID and implementation class, write a typed task + extension with the Provider API, run TestKit/consumer builds, read plugin descriptors/markers, and distinguish building a plugin from publishing a plugin.

## 18. Pre-production checklist for bringing a plugin into a real project

- [ ] Chosen the right plugin type: Project/Settings/Gradle; not confusing a script plugin with a binary plugin.
- [ ] Standalone plugin project has `settings.gradle`, `build.gradle`, and proper Java source packages.
- [ ] Applied `java-gradle-plugin`; no redundant Gradle API dependency declarations.
- [ ] `gradlePlugin.plugins` has a unique plugin ID and an existing `implementationClass`.
- [ ] Plugin descriptor is generated properly under `META-INF/gradle-plugins`.
- [ ] `Plugin.apply` only registers/configures, doing no file writes or network work.
- [ ] Uses `tasks.register` and `Property/Provider/RegularFileProperty` instead of eager reads/absolute paths.
- [ ] Typed tasks have `@Input`/`@OutputFile` and appropriate declarations.
- [ ] Task outputs reside under the module build directory, without colliding with sources or other task outputs.
- [ ] `validatePlugins` PASSES, and JUnit/TestKit functional tests PASS.
- [ ] TestKit fixtures apply the plugin via `plugins {}` and use `withPluginClasspath()`.
- [ ] Tests cover defaults, overrides, error paths, and exact output bytes/newlines.
- [ ] Gradle/JDK toolchain/consumer compatibility verified.
- [ ] Plugin runtime does not rely on internal Gradle APIs.
- [ ] Local consumer uses included builds with relative paths, not hard-coded to a developer machine.
- [ ] Maven publication includes both implementation and plugin marker if consumed via published `plugins {}`.
- [ ] Tested published marker in an independent consumer, not solely via composite substitution.
- [ ] Release metadata, license/SCM, and repository credentials follow policy.
- [ ] No secrets in build scripts or TestKit fixtures/logs.
- [ ] Verified configuration-cache/parallel behavior when supported by the plugin.
- [ ] Plugin Portal deployment credentials are not exposed to untrusted CI jobs.
- [ ] Never overwrite a release version or swap the binary while keeping the same plugin version.
- [ ] Update release notes/compatibility docs when upgrading Gradle APIs/plugin behavior.

## 19. Official Gradle documentation

- [Gradle — Java Gradle Plugin Development Plugin](https://docs.gradle.org/current/userguide/java_gradle_plugin.html): `java-gradle-plugin`, `gradlePlugin.plugins`, descriptor generation, `validatePlugins`, TestKit metadata, and Maven marker publications.
- [Gradle — Implementing Plugins](https://docs.gradle.org/current/userguide/implementing_gradle_plugins.html): script/precompiled/binary plugin choices.
- [Gradle — Writing Plugins](https://docs.gradle.org/current/userguide/writing_plugins.html): binary plugins and how to build/share Gradle build logic.
- [Gradle — Testing Gradle Plugins](https://docs.gradle.org/current/userguide/testing_gradle_plugins.html): unit/integration/functional testing levels.
- [Gradle — Testing Build Logic with TestKit](https://docs.gradle.org/current/userguide/test_kit.html): GradleRunner, `withPluginClasspath`, and plugin-under-test injection.
- [Gradle — Plugin Development API](https://docs.gradle.org/current/javadoc/org/gradle/plugin/devel/plugins/JavaGradlePluginPlugin.html): Java Gradle Plugin Development plugin implementation.
- [Gradle — Composite Builds](https://docs.gradle.org/current/userguide/composite_builds.html): `pluginManagement.includeBuild` and included-build plugin resolution.
- [Gradle — Publishing Gradle Plugins](https://docs.gradle.org/current/userguide/publishing_gradle_plugins.html): marker modules, Plugin Publish Plugin, and Portal publication.
- [Gradle — Gradle Plugin Portal](https://plugins.gradle.org/): plugin IDs, published versions, and release metadata.
- [Gradle — Task Configuration Avoidance](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html): `TaskProvider` and `register`.
- [Gradle — Lazy Configuration](https://docs.gradle.org/current/userguide/lazy_configuration.html): managed properties/Provider API.
- [Gradle — Gradle Task Validation](https://docs.gradle.org/current/userguide/validation_problems.html): task property annotations/validation diagnostics.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): configuration-cache compatible plugin design.
- [Gradle — Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html): compile toolchain/runtime compatibility.
