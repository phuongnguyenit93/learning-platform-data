# Unit Testing Logic and Functional Build Testing with Gradle TestKit

## 1. Why does a Gradle plugin need multiple testing layers?

A Gradle plugin can contain pure Java logic, Gradle `Project` configuration, custom task types, and task execution actions. Testing a Java function with JUnit alone does not guarantee the plugin actually works when users write `plugins { id '...' }` in `build.gradle`. Conversely, running a full functional build for every edge case is slow, makes pinpointing failures harder, and is inconvenient for testing every logic branch.

This lesson belongs to **Build Tool Gradle → Plugin Development**, focusing on two pillars:

- **Unit tests:** test small units of logic with JUnit 5 without starting a new Gradle build. When verifying plugin configuration, `ProjectBuilder` can construct a lightweight `Project` and check registered tasks/extensions.
- **Functional tests:** use **Gradle TestKit** (the `GradleRunner` API) to create a project fixture, apply the plugin like a real user, execute one or more Gradle tasks, and assert outputs, task outcomes, and expected failures/successes.

These layers complement rather than replace each other. A task might be registered properly in `ProjectBuilder` yet fail in `@TaskAction`, or run locally yet lack input/output annotations and break caching. Choose the test type based on **what needs to be proved**.

**After this lesson you will be able to:**

1. Distinguish unit, `ProjectBuilder` configuration, integration, and functional tests.
2. Create a **Java 17+ binary Gradle plugin** via `java-gradle-plugin`, with pure logic, a managed extension, and a custom task.
3. Write JUnit Jupiter unit tests for output, Unicode, and invalid input.
4. Use `ProjectBuilder` to verify plugin application, extension defaults, and task wiring without invoking task actions.
5. Use TestKit `GradleRunner` to run real fixtures, calling `build()` for success and `buildAndFail()` for intentional failures.
6. Understand `withPluginClasspath()`, `pluginUnderTestMetadata`, `TaskOutcome`, TestKit directories, and version compatibility.
7. Separate functional tests into their own task/source set when CI speed and independent reports are needed.
8. Avoid common pitfalls involving `Project` inside task actions, test caches, version matrices, stdout, and plugin resolution.

This lesson uses **Groovy DSL** (`build.gradle`), **Java 17+**, **JUnit Jupiter 5.11.4**, and a compatible Gradle Wrapper. Examples labeled "extension" or "alternative" must not be pasted into the baseline without following the corresponding conversion steps.

## 2. Choosing the right testing layer for a Gradle plugin

| Layer | Subject | Tools | Runs an independent Gradle build? | Executes task actions? |
| --- | --- | --- | --- | --- |
| Pure logic unit | Format, parse, validate, mapping functions. | JUnit Jupiter/AssertJ/Mockito as needed. | **No**. | No. |
| Project configuration unit | Can plugin apply, are extension/task conventions right? | `ProjectBuilder` + JUnit. | **No**; builds Project model in the test process. | Normally **no**. |
| Logic integration | Multiple classes, filesystem/service adapters, collaborators. | JUnit + test fixtures, fake services. | Not required. | Possible, yet does not prove plugin DSL works. |
| Functional build | Consumer applies plugin via `plugins { }`, task runs, file/report/output. | **Gradle TestKit + GradleRunner**. | **Yes**, via Tooling API. | **Yes** when task is selected. |
| Manual smoke | Using the plugin in a real sample project. | Gradle Wrapper/Composite Build. | Yes. | Yes. |

**Rule:** pure Java logic should be tested **quickly and thoroughly** with unit tests. Behavior known only to Gradle (plugin IDs, managed extensions, task configuration, task outcomes, lifecycle, classpath, actual execution) needs **functional tests** or verification through the appropriate Gradle API.

### 2.1. Why is ProjectBuilder not enough?

`ProjectBuilder.builder().build()` constructs a `Project` inside the test JVM, letting you apply a plugin and inspect `Task`/`Extension` objects. However, it **does not simulate the full build lifecycle**, dependency resolution, project settings, execution ordering, or user-facing task outcomes of a real build. Gradle docs emphasize that `ProjectBuilder` fits configuration checks; **GradleRunner** fits functional behavior.

### 2.2. Why doesn't TestKit replace all unit tests?

Each `GradleRunner.build()` call may start Gradle, evaluate the fixture, set up classloaders, and execute the task graph. A validator with 30 edge cases can be tested in a few milliseconds with JUnit without spawning 30 Gradle builds. When bugs occur in formatting/parsing, unit tests give more direct diagnostics than functional build logs.

**Good design:** extract testable business rules into **pure Java classes** invoked by the task. Functional tests verify the end-to-end path from plugin ID → extension → task property → task action → stdout/file output.

## 3. Lab architecture: one plugin, three test targets

The sample plugin has ID **`example.greeting`**, providing:

- `GreetingFormatter.format(String)`: pure Java logic; returns `Hello, Team!` and rejects null/blank.
- `GreetingExtension`: Gradle managed extension with `Property<String> recipient`, default value `Gradle`.
- `GreetingTask`: custom task type with `@Input Property<String>` and `@TaskAction` printing the greeting.
- `GreetingPlugin`: registers extension `greeting` and task `greet`; wires the task's convention to the extension via the Provider/Property API.

Flow:

```text
Consumer build.gradle
    |
    +-- plugins { id 'example.greeting' }
    |     |
    |     +-- GreetingPlugin.apply(Project)
    |             |
    |             +-- extension "greeting"
    |             |       recipient = "Gradle" (default)
    |             |
    |             +-- task "greet" : GreetingTask
    |                     recipient.convention(extension.recipient)
    |
    +-- greeting { recipient.set('Team') }  [optional]
    |
    v
Gradle executes :greet
    |
    +-- @TaskAction
    +-- GreetingFormatter.format(recipient.get())
    +-- stdout "Hello, Team!"
```

**Two distinct verification paths:**

1. Unit tests call `GreetingFormatter.format` directly; `ProjectBuilder` inspects the extension and task property.
2. TestKit creates a `build.gradle` in a temporary directory, requests `example.greeting`, actually invokes `greet`, and asserts output + `TaskOutcome`.

## 4. Environment setup and project structure

Requires JDK **17+**; the Gradle Wrapper is pinned to a Gradle version supporting the JVM in use (Gradle 9.x requires the Gradle Daemon to run on Java 17+). Examples use Groovy DSL; JUnit Jupiter and JUnit Platform Launcher are fetched from Maven Central on first run, so network access or a valid dependency cache is required.

Create the directory tree:

```text
greeting-gradle-plugin/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
└── src/
    ├── main/java/example/plugin/
    │   ├── GreetingFormatter.java
    │   ├── GreetingExtension.java
    │   ├── GreetingTask.java
    │   └── GreetingPlugin.java
    └── test/java/example/plugin/
        ├── GreetingFormatterTest.java
        ├── GreetingPluginConfigurationTest.java
        └── GreetingPluginFunctionalTest.java
```

Gradle Wrapper files must come from `gradle init` or be generated with `gradle wrapper` using a suitable installed Gradle. `build.gradle` alone **does not automatically generate** `gradlew`/`gradlew.bat`.

### 4.1. File settings.gradle

```groovy
rootProject.name = 'greeting-gradle-plugin'
```

### 4.2. Complete build.gradle

```groovy
plugins {
    id 'java-gradle-plugin'
}

group = 'example.plugin'
version = '1.0.0'

repositories {
    mavenCentral()
}

tasks.withType(JavaCompile).configureEach {
    options.release = 17
}

gradlePlugin {
    plugins {
        greeting {
            id = 'example.greeting'
            implementationClass =
                'example.plugin.GreetingPlugin'
        }
    }
}

dependencies {
    testImplementation platform('org.junit:junit-bom:5.11.4')
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

tasks.named('test', Test) {
    useJUnitPlatform()
    testLogging {
        events 'passed', 'failed', 'skipped'
    }
}
```

**Explanation:**

1. `java-gradle-plugin` is the official plugin supporting binary Gradle plugin development, applying Java library behavior, adding the Gradle API for compilation, and integrating TestKit.
2. `gradlePlugin.plugins.greeting` registers plugin ID `example.greeting` with Java implementation `example.plugin.GreetingPlugin`. The block name `greeting` is not the plugin ID.
3. `options.release=17` tells the compiler to target Java 17 bytecode and restrict Java APIs to Java 17. It does not install a JDK; an appropriate JDK compiler is still needed.
4. JUnit BOM `5.11.4` aligns Jupiter and Platform versions, while `junit-jupiter` supplies the API/engine. Launcher ensures Gradle runs cleanly on JUnit Platform.
5. `useJUnitPlatform()` tells the `test` task to discover JUnit Jupiter `@Test` methods.
6. `java-gradle-plugin` **automatically adds** `gradleTestKit()` to test dependencies by convention and generates plugin-under-test metadata; the lab does not have to add `testImplementation gradleTestKit()` manually.
7. When building the plugin, Gradle also provides `pluginDescriptors`, `pluginUnderTestMetadata`, and `validatePlugins`. They handle plugin registration, TestKit classpath, and validation—not all of them are JUnit test cases.

**Do not use `id 'java'` instead of `java-gradle-plugin` in this lab:** the plain Java plugin does not generate plugin descriptors or integrate TestKit metadata for the plugin-under-test.

## 5. Production code: pure logic ready for unit testing

### 5.1. File src/main/java/example/plugin/GreetingFormatter.java

```java
package example.plugin;

public final class GreetingFormatter {
    private GreetingFormatter() {
    }

    public static String format(String recipient) {
        if (recipient == null || recipient.isBlank()) {
            throw new IllegalArgumentException(
                    "recipient must not be blank");
        }
        return "Hello, " + recipient + "!";
    }
}
```

**Why extract this class?** It imports no `Project`, `Task`, or TestKit types. The method has concrete inputs/outputs, reads no filesystem or network, and does not depend on the Gradle Daemon. Testing null, blank, Unicode, and happy-path branches is instantaneous.

**Deterministic behavior:**

| Input | Behavior |
| --- | --- |
| `"Gradle"` | Returns `"Hello, Gradle!"`. |
| `"Team"` | Returns `"Hello, Team!"`. |
| `"Việt Nam"` | Returns `"Hello, Việt Nam!"`. |
| `""`, `"   "`, `null` | Throws `IllegalArgumentException` with message `recipient must not be blank`. |

`String.isBlank()` is a Java 11+ API, valid on Java 17. The method intentionally **does not trim** non-blank strings: `format(" Team ")` preserves whitespace; if business requirements demand trimming, update both the spec and corresponding unit tests.

### 5.2. File src/main/java/example/plugin/GreetingExtension.java

```java
package example.plugin;

import org.gradle.api.provider.Property;

public abstract class GreetingExtension {
    public abstract Property<String> getRecipient();
}
```

This is a **Gradle-managed abstract type**; Gradle creates the implementation when the plugin calls `extensions.create(...)`. Never call `new GreetingExtension()` or write a manual constructor. `Property<String>` models configuration whose provider/convention resolves lazily.

### 5.3. File src/main/java/example/plugin/GreetingTask.java

```java
package example.plugin;

import org.gradle.api.DefaultTask;
import org.gradle.api.provider.Property;
import org.gradle.api.tasks.Input;
import org.gradle.api.tasks.TaskAction;
import org.gradle.work.DisableCachingByDefault;

@DisableCachingByDefault(
        because = "This task only prints to the console.")
public abstract class GreetingTask extends DefaultTask {

    @Input
    public abstract Property<String> getRecipient();

    @TaskAction
    public void printGreeting() {
        String text = GreetingFormatter.format(
                getRecipient().get());
        System.out.println(text);
    }
}
```

**Why configure it this way?**

- `@Input` marks `recipient` as a task input, telling Gradle which property affects behavior.
- `Property<String>` is a managed task property rather than an opaque mutable field invisible to Gradle.
- `@TaskAction` marks the method invoked by Gradle when the task executes. Unit testing a pure class does not prove this method ran.
- `GreetingFormatter.format` is invoked from `TaskAction`; if blank, the task fails as required.
- `System.out.println` is used **only in this example** to assert exact stdout easily; real plugins normally use `getLogger().lifecycle(...)` and design proper output artifacts/reports.
- The task **creates no output files** and therefore cannot be marked `@CacheableTask`. `@DisableCachingByDefault` explicitly documents why caching is disabled; never write a test expecting `TaskOutcome.FROM_CACHE` for this task.
- `printGreeting()` accesses only the managed property and pure class; it does not capture or dereference a live `Project` object inside the task action. That makes it friendlier to the Configuration Cache.

### 5.4. File src/main/java/example/plugin/GreetingPlugin.java

```java
package example.plugin;

import org.gradle.api.Plugin;
import org.gradle.api.Project;

public final class GreetingPlugin implements Plugin<Project> {

    @Override
    public void apply(Project project) {
        GreetingExtension extension =
                project.getExtensions().create(
                        "greeting", GreetingExtension.class);

        extension.getRecipient().convention("Gradle");

        project.getTasks().register(
                "greet", GreetingTask.class, task -> {
                    task.setGroup("demo");
                    task.setDescription(
                            "Prints a configurable greeting.");
                    task.getRecipient().convention(
                            extension.getRecipient());
                });
    }
}
```

**Reading the configuration flow:**

1. `GreetingPlugin implements Plugin<Project>`: used in a project's `build.gradle`.
2. `extensions.create("greeting", ...)`: registers the extension so consumers can write `greeting { recipient.set('Team') }`.
3. `extension.getRecipient().convention("Gradle")`: sets the default without **forcing an override** over user configuration.
4. `tasks.register("greet", GreetingTask.class, ...)`: creates the task lazily; Gradle may skip realizing it if an invocation does not need it.
5. `task.getRecipient().convention(extension.getRecipient())`: wires the task input to the extension's Provider/Property. When consumers change `greeting.recipient`, the task receives the new value without reading the extension directly inside `TaskAction`.
6. No `afterEvaluate` needed to wait for the consumer to set properties; provider conventions resolve through the Gradle model.
7. Does not apply the Java plugin to the consumer, because a greeting task needs no Java source sets. The plugin development build needs `java-gradle-plugin`, yet the authored plugin does not have to create `JavaCompile` tasks in every project applying it.

**Configuration result:** a project applying `example.greeting` has a `:greet` task and a `greeting` extension. That is precisely what `ProjectBuilder` verifies first, followed by TestKit verifying real execution.

## 6. Unit tests for pure logic using JUnit Jupiter

**File** `src/test/java/example/plugin/GreetingFormatterTest.java`:

```java
package example.plugin;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class GreetingFormatterTest {

    @Test
    void formatsNormalRecipient() {
        assertEquals(
                "Hello, Team!",
                GreetingFormatter.format("Team"));
    }

    @Test
    void supportsUnicode() {
        assertEquals(
                "Hello, Việt Nam!",
                GreetingFormatter.format("Việt Nam"));
    }

    @Test
    void rejectsEmpty() {
        IllegalArgumentException error =
                assertThrows(
                        IllegalArgumentException.class,
                        () -> GreetingFormatter.format(""));
        assertEquals(
                "recipient must not be blank",
                error.getMessage());
    }

    @Test
    void rejectsBlankAndNull() {
        assertThrows(
                IllegalArgumentException.class,
                () -> GreetingFormatter.format("   "));
        assertThrows(
                IllegalArgumentException.class,
                () -> GreetingFormatter.format(null));
    }
}
```

**There are 4 JUnit test methods.** The fourth tests two invalid inputs inside one method. When run, there is no Java stdout because the test code does not call `System.out.println` or execute task `greet`.

Linux/macOS:

```bash
./gradlew test --tests example.plugin.GreetingFormatterTest
```

Windows PowerShell:

```powershell
.\gradlew.bat test --tests example.plugin.GreetingFormatterTest
```

With proper sources and build script, all **4 tests PASS**. Do not guess exact line-by-line Gradle output: `testLogging` lists test names/statuses and Gradle may emit task execution warnings.

**Takeaway:** pure unit tests catch business-logic bugs such as Unicode handling, error messages, and null handling. They **do not yet verify** the `example.greeting` plugin ID, extension wiring, or `greet` execution.

### 6.1. Test discovery and JUnit Platform

For JUnit Jupiter, use `@Test` from `org.junit.jupiter.api`. The build script must put the API/engine on the test classpath and call `useJUnitPlatform()` on the `Test` task. Forgetting the engine/launcher can fail with "cannot create test task" or discover no tests depending on Gradle/JUnit version. Do not arbitrarily switch `@Test` to JUnit 4 as a workaround.

In CI, default XML test reports live under `build/test-results/test/`, HTML under `build/reports/tests/test/index.html`. When filtering with `--tests`, reports reflect only **the selected subset of tests**, not all 8 tests of the lab.

## 7. Plugin configuration unit test with ProjectBuilder

`ProjectBuilder` comes from the Gradle test fixtures API (`org.gradle.testfixtures.ProjectBuilder`) and runs inside the plugin build's test JVM. It builds a `Project` so you can:

- Apply the plugin implementation directly.
- Verify the extension exists and has its default value.
- Verify the task is registered with the right type.
- Read task properties/configuration via API.

**File** `src/test/java/example/plugin/GreetingPluginConfigurationTest.java`:

```java
package example.plugin;

import org.gradle.api.Project;
import org.gradle.testfixtures.ProjectBuilder;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

class GreetingPluginConfigurationTest {

    @Test
    void registersExtensionAndTaskWithDefaults() {
        Project project = ProjectBuilder.builder()
                .withName("test-project")
                .build();

        project.getPluginManager().apply(GreetingPlugin.class);

        GreetingExtension extension = project
                .getExtensions()
                .getByType(GreetingExtension.class);
        assertNotNull(extension);
        assertEquals(
                "Gradle",
                extension.getRecipient().get());

        GreetingTask task = (GreetingTask) project
                .getTasks()
                .getByName("greet");
        assertNotNull(task);
        assertEquals(
                "Gradle",
                task.getRecipient().get());
    }
}
```

**There is 1 unit test** at this layer. It uses `ProjectBuilder`, not `GradleRunner`.

**Limitations of this assertion:**

- `ProjectBuilder` applies `GreetingPlugin.class` **directly**; the test does not check the plugin descriptor or requesting it via `plugins { id 'example.greeting' }`.
- `getTasks().getByName("greet")` realizes the task for inspection; it does not execute `@TaskAction`.
- The `recipient` value is asserted before running a real Gradle task.
- It does not guarantee the plugin works across Gradle versions, prove input/output annotations satisfy validation, or test Gradle CLI arguments and task graphs.

**Do not try calling `task.getActions().get(0).execute(task)` to simulate Gradle execution.** Task actions rely on lifecycle, state, filesystem services, and task graph assumptions; TestKit is required for end-to-end execution.

### 7.1. Can Mockito/MockK replace ProjectBuilder?

Mocks help when testing a complex service/function with clear collaborators. However, mocking all of `Project`, `TaskContainer`, `ExtensionContainer`, Providers, and `PluginManager` builds a "fake Gradle" that behaves differently from real Gradle. For plugin configuration, `ProjectBuilder` is relatively lightweight. For execution behavior, TestKit is far more reliable.

**Code extraction tip:** keep complex logic in pure Java services with explicit inputs/outputs so they can be unit tested without mocking `Project`. The plugin simply wires the Gradle model to those services via managed properties.

## 8. Functional testing with Gradle TestKit

TestKit provides `org.gradle.testkit.runner.GradleRunner`, an API that runs a **separate** Gradle build via the Tooling API. It does not merely call the task action in the same JVM like a unit test.

Steps of a functional test:

1. Create a temporary fixture directory.
2. Write the fixture's `settings.gradle` and `build.gradle`.
3. Put the plugin-under-test onto the fixture plugin classpath.
4. Configure the runner with `withProjectDir(...)`, `withArguments(...)`, and `withPluginClasspath()`.
5. Call `build()` when expecting success, or `buildAndFail()` when expecting failure.
6. Assert `BuildResult.getOutput()`, `result.task(":greet").getOutcome()`, and any files generated by the task.

### 8.1. How does withPluginClasspath() work?

The plugin test project and the `GradleRunner` fixture **do not share a classloader by default**. Without classpath setup, a fixture containing:

```groovy
plugins {
    id 'example.greeting'
}
```

fails with `Plugin [id: 'example.greeting'] was not found` because the plugin is not published.

`java-gradle-plugin` integrates TestKit via:

- `gradleTestKit()` dependency in the test source set.
- The `pluginUnderTestMetadata` task, generating metadata listing the implementation classpath of the plugin under development.
- `GradleRunner.withPluginClasspath()` reading that metadata and injecting plugin classes/dependencies into the **fixture build** so `plugins { }` resolves it.

Gradle docs emphasize that this automatic injection applies when the fixture **requests the plugin using the plugins DSL**. It requires no `publishToMavenLocal` or manual edits to `~/.gradle/caches`.

**Limitation:** if the plugin implementation has only a `compileOnly` dependency on an external plugin's API, the fixture may hit `ClassNotFoundException` due to missing runtime classes. In that case use an appropriate dependency/runtime strategy, or have the test fixture resolve the plugin from a local Maven repository per Gradle docs; do not expect `withPluginClasspath()` to bundle every `compileOnly` dependency automatically.

### 8.2. File src/test/java/example/plugin/GreetingPluginFunctionalTest.java

```java
package example.plugin;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

import org.gradle.testkit.runner.BuildResult;
import org.gradle.testkit.runner.GradleRunner;
import org.gradle.testkit.runner.TaskOutcome;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

class GreetingPluginFunctionalTest {

    @TempDir
    Path projectDir;

    private void writeFixture(String extraConfiguration)
            throws IOException {
        Files.writeString(
                projectDir.resolve("settings.gradle"),
                "rootProject.name = 'greeting-fixture'\n");

        Files.writeString(
                projectDir.resolve("build.gradle"),
                "plugins { id 'example.greeting' }\n"
                        + extraConfiguration + "\n");
    }

    private GradleRunner runner() {
        return GradleRunner.create()
                .withProjectDir(projectDir.toFile())
                .withArguments(
                        "greet",
                        "--stacktrace",
                        "--console=plain")
                .withPluginClasspath();
    }

    @Test
    void defaultGreetingRunsSuccessfully()
            throws IOException {
        writeFixture("");

        BuildResult result = runner().build();

        assertTrue(result.getOutput()
                .contains("Hello, Gradle!"));
        assertNotNull(result.task(":greet"));
        assertEquals(
                TaskOutcome.SUCCESS,
                result.task(":greet").getOutcome());
    }

    @Test
    void configuredRecipientIsUsed() throws IOException {
        writeFixture(
                "greeting { recipient.set('Team') }");

        BuildResult result = runner().build();

        assertTrue(result.getOutput()
                .contains("Hello, Team!"));
        assertNotNull(result.task(":greet"));
        assertEquals(
                TaskOutcome.SUCCESS,
                result.task(":greet").getOutcome());
    }

    @Test
    void blankRecipientFailsTheBuild() throws IOException {
        writeFixture(
                "greeting { recipient.set('   ') }");

        BuildResult result = runner().buildAndFail();

        assertTrue(result.getOutput()
                .contains("recipient must not be blank"));
        assertNotNull(result.task(":greet"));
        assertEquals(
                TaskOutcome.FAILED,
                result.task(":greet").getOutcome());
    }
}
```

**There are 3 TestKit functional test methods.** In the baseline total:

- `GreetingFormatterTest`: 4 tests.
- `GreetingPluginConfigurationTest`: 1 ProjectBuilder test.
- `GreetingPluginFunctionalTest`: 3 TestKit functional tests.
- **Total: 8 JUnit tests**, including **3 Gradle fixture executions**.

**Independence:**

- Each JUnit Jupiter method gets a fresh test class instance by default lifecycle, and `@TempDir` creates a separate directory per fixture. No shared mutable `build.gradle` across tests.
- `Files.writeString` (Java 11+) creates real fixture files. `\n` in the Java string is a newline character, **not literal backslash+n characters in the resulting file**.
- `withPluginClasspath()` enables the local plugin to be requested with `plugins { id 'example.greeting' }`.
- `withArguments("greet", ...)` runs the fixture's **`greet` task**, not the plugin project's `test` task.
- `result.task(":greet")` looks up the task by **Gradle task path**; `assertNotNull` catches bugs where plugin ID/application or task creation failed.
- `TaskOutcome.SUCCESS`/`FAILED` proves Gradle executed the task with the expected outcome, stronger than merely checking a log substring.
- The invalid-input test calls **`buildAndFail()`** to specify "the build must fail as designed." Calling `build()` there would throw a test-runner exception even when the plugin behaves properly.
- `--stacktrace` includes the root cause in failure stderr/output, helpful when asserting `recipient must not be blank`. Never snapshot full stacktrace text as a golden file since Gradle/JDK versions alter details.

### 8.3. Running all tests

Linux/macOS:

```bash
./gradlew clean test --console=plain
```

Windows PowerShell:

```powershell
.\gradlew.bat clean test --console=plain
```

With compatible Gradle/JDK/Maven Central, **8 tests PASS**. TestKit takes longer than unit tests because it runs separate builds; Gradle logs can differ across runs, so never fabricate an exact console transcript for all Gradle tasks.

To run only the pure unit tests:

```bash
./gradlew test \
  --tests example.plugin.GreetingFormatterTest
```

Run only the ProjectBuilder test:

```bash
./gradlew test \
  --tests example.plugin.GreetingPluginConfigurationTest
```

Run only the TestKit functional tests:

```bash
./gradlew test \
  --tests example.plugin.GreetingPluginFunctionalTest
```

These are **name filters on Gradle's `Test` task**, not a separate `functionalTest` task. In the baseline all three classes reside in `src/test/java` and share the `test` task.

### 8.4. Using TestKit to test errors rather than masking them

To prove a plugin handles a **build failure**, a test should:

1. Create a fixture with invalid input.
2. Call `buildAndFail()`.
3. Assert the task is `FAILED` and the error message gives useful diagnostics.
4. Avoid asserting exact full stacktraces or temporary paths.

Conversely, calling `buildAndFail()` when expecting success causes the test to fail because the runner received an unexpected success. Choosing the right runner method is part of the test specification.

**Note:** `buildAndFail()` confirms "the build failed as expected," **not yet** that it failed **for the right reason**. Always assert the message, task path, or relevant file state rather than just invoking the runner.

## 9. Verifying the real plugin from a minimal consumer build

To test manually outside TestKit, first publish the plugin to Maven Local or connect the plugin development build via a **Composite Build**. This step is unnecessary for TestKit because `withPluginClasspath()` already supplies the plugin to fixtures.

For example, when the plugin project is in `greeting-gradle-plugin/` and the consumer is a sibling directory `demo-consumer/`, file `demo-consumer/settings.gradle`:

```groovy
pluginManagement {
    includeBuild('../greeting-gradle-plugin')
}

rootProject.name = 'demo-consumer'
```

File `demo-consumer/build.gradle`:

```groovy
plugins {
    id 'example.greeting'
}

greeting {
    recipient.set('Team')
}
```

Use the consumer's existing Wrapper:

```bash
./gradlew greet --console=plain
```

Task output:

```text
Hello, Team!
```

**Difference:** the consumer uses `pluginManagement.includeBuild` to resolve real plugin source; TestKit tests only need `withPluginClasspath()` from plugin-under-test metadata. Do not try to copy the entire plugin project into the `@TempDir` TestKit fixture when relying on automatic injection.

This is a **manual consumer smoke test**, distinct from the 3 TestKit test methods. It helps catch layout/publishing/composite-resolution issues that TestKit's injected classpath does not necessarily reproduce.

## 10. Mastering the GradleRunner API

### 10.1. Essential methods

| API | Meaning |
| --- | --- |
| `GradleRunner.create()` | Creates a test runner. |
| `withProjectDir(File)` | Sets the fixture project directory; must contain valid build scripts. |
| `withArguments(String...)` | Sets tasks and Gradle CLI flags for the fixture. |
| `withPluginClasspath()` | Uses plugin-under-test classpath metadata from `java-gradle-plugin`. |
| `build()` | Expects build success; throws an exception if the build fails. |
| `buildAndFail()` | Expects build failure; throws an exception if the build succeeds. |
| `withGradleVersion("9.0")` | Selects a specific Gradle distribution for cross-version testing. |
| `withTestKitDir(File)` | Specifies the TestKit working directory for the runner. |
| `withDebug(true)` | Enables debugging build logic when needed; affects execution mode. |
| `forwardOutput()` | Forwards build output to the test process console, helpful during debugging. |

Do not confuse `withArguments` on the runner with Java application arguments: these are **Gradle command-line arguments**, such as `greet`, `--stacktrace`, `--offline`, or `--configuration-cache`.

### 10.2. BuildResult and TaskOutcome

`BuildResult` provides:

- `getOutput()`: retrieves captured log/output from the runner.
- `task(":greet")`: retrieves the `BuildTask` by task path; returns `null` if the task was not part of the result.
- `task(":greet").getOutcome()`: retrieves the `TaskOutcome`.

Common outcomes to know:

| Outcome | Explanation |
| --- | --- |
| `SUCCESS` | Task ran and succeeded. |
| `FAILED` | Task ran and failed. |
| `UP_TO_DATE` | Task inputs/outputs were unchanged, so execution was skipped per up-to-date checks. |
| `FROM_CACHE` | Outputs were restored from the Gradle build cache. |
| `SKIPPED` | Task was skipped due to a condition/disabled state/skip reason. |
| `NO_SOURCE` | Source-processing/compilation task had no sources to process. |

**Do not assert every task must be `SUCCESS` when caching/up-to-date behavior applies.** For a `@CacheableTask` with real output files, a second run may be `UP_TO_DATE` or `FROM_CACHE`. The lab's console-printing task **has no output file**, so each fresh TestKit fixture executes with `SUCCESS`/`FAILED` as tested.

### 10.3. What not to assert with output strings

Brittle example:

```java
// ANTI-PATTERN: do not snapshot exact full Gradle log lines.
assertEquals("BUILD SUCCESSFUL in 1s\n", result.getOutput());
```

Stdout includes Gradle task banners, warnings, daemon messages, timings, and plugin logs that vary by Gradle/JDK. Instead:

```java
assertTrue(result.getOutput().contains("Hello, Team!"));
assertEquals(
        TaskOutcome.SUCCESS,
        result.task(":greet").getOutcome());
```

This is a **fragment inside a test where `result` already exists**, not a standalone Java class. For file outputs, asserting file contents/hashes is even stronger than checking console output.

### 10.4. stdout vs. logger in Gradle tasks

The lab uses `System.out.println` so TestKit captures a consistent marker. In production plugins, prefer the Gradle logger:

```java
getLogger().lifecycle(
        GreetingFormatter.format(getRecipient().get()));
```

This **replaces the print body** in `GreetingTask`, not a standalone function. With `lifecycle` logging, Gradle `--quiet` suppresses the message; tests must then pick an appropriate log level rather than assuming the text always appears. Know exactly which log level your plugin emits when asserting output.

## 11. Unit test, ProjectBuilder, or TestKit: choosing by question

### 11.1. "Does the input normalization function behave correctly?"

Use a pure unit test covering null, empty, blank, Unicode, max length, normalization, and exception messages. No `GradleRunner` needed.

### 11.2. "After applying the plugin, do task `greet` and default `Gradle` exist?"

Use `ProjectBuilder` to inspect extensions/tasks via API. Never assume the task action has executed.

### 11.3. "Does requesting the plugin ID in `plugins {}` work?"

Use TestKit with a `plugins { id 'example.greeting' }` fixture and `withPluginClasspath()`. `ProjectBuilder` applies the class directly and therefore never checks plugin descriptor mapping.

### 11.4. "Does the task consume the extension input and print the right output?"

Use TestKit `build()` with `greeting { recipient.set('Team') }`, asserting both the message and `TaskOutcome.SUCCESS`.

### 11.5. "Does blank input fail the build with a clear error?"

Use TestKit `buildAndFail()`; assert task `FAILED` and the error message.

### 11.6. "Do build cache and incremental builds work properly?"

Must use a custom task **that actually produces output files**, `@Input`/`@OutputFile` or `@OutputDirectory` annotations, and `@CacheableTask` when the contract fits. Run the fixture repeatedly with `--build-cache`, vary inputs, and inspect file contents and `TaskOutcome`; the lab's stdout-only task does **not** represent a cacheable task.

### 11.7. "Does the plugin run on other Gradle versions?"

Use `withGradleVersion` in TestKit across a matrix of supported Gradle/JDK combinations; note some behaviors/APIs differ between versions. Never assume just because CI has Java 17 that every older Gradle version can run on it.

## 12. Separating functional tests into a dedicated source set and task

In the baseline, all 8 tests live in `src/test/java` and run under `test`. For larger plugins, you may want:

- `test` running fast unit/`ProjectBuilder` tests on every commit.
- `functionalTest` running slower TestKit builds with separate reports.
- `check` depending on both so CI quality gates stay complete.

This is an **extension option**. If adopted, you must **move** `GreetingPluginFunctionalTest.java` from `src/test/java/example/plugin` to `src/functionalTest/java/example/plugin` so duplicate copies do not exist.

### 12.1. Additional configuration in the plugin build

After the baseline `plugins`, `repositories`, and `dependencies` blocks, **append** to the end of `build.gradle`:

```groovy
def functionalTest = sourceSets.create('functionalTest')

configurations.named('functionalTestImplementation') {
    extendsFrom configurations.testImplementation
}
configurations.named('functionalTestRuntimeOnly') {
    extendsFrom configurations.testRuntimeOnly
}

gradlePlugin {
    testSourceSets functionalTest
}

tasks.register('functionalTest', Test) {
    group = 'verification'
    description = 'Runs Gradle TestKit functional tests.'
    testClassesDirs = functionalTest.output.classesDirs
    classpath = functionalTest.runtimeClasspath
    useJUnitPlatform()
    shouldRunAfter tasks.named('test')
}

tasks.named('check') {
    dependsOn tasks.named('functionalTest')
}
```

Explanation:

1. `sourceSets.create('functionalTest')` creates source roots `src/functionalTest/java`, `src/functionalTest/resources`, and associated configurations.
2. `functionalTestImplementation.extendsFrom(testImplementation)` lets the new source set share declared JUnit/TestKit dependencies; `functionalTestRuntimeOnly` inherits the launcher runtime.
3. `gradlePlugin.testSourceSets functionalTest` tells the plugin development plugin to prepare **plugin-under-test metadata** for this source set, keeping `withPluginClasspath()` working outside the `test` source set.
4. `testClassesDirs` and `classpath` point to the **actual `functionalTest` source set**, not the old `test` source set `classesDirs`.
5. `shouldRunAfter test` orders them **if both tasks are in the graph**, without adding unit tests as a hard dependency of `functionalTest`.
6. `check.dependsOn functionalTest` makes the CI lifecycle run functional tests in addition to `test`, which the Java plugin already wires into `check`.
7. `gradlePlugin.testSourceSets` does not automatically create a `functionalTest` task from the source set. You must register the `Test` task or use a compatible JVM Test Suite DSL.

**Note on configuration inheritance:** `extendsFrom` reuses JUnit/TestKit dependencies cleanly for the lab; in production, manage dependency buckets explicitly so unnecessary test-only libraries do not leak onto `functionalTest` runtime. An alternative is declaring `functionalTestImplementation`/`functionalTestRuntimeOnly` directly to keep the graph minimal.

### 12.2. Commands to run after splitting

```bash
./gradlew clean test functionalTest --console=plain
./gradlew check --console=plain
./gradlew functionalTest \
  --tests example.plugin.GreetingPluginFunctionalTest
```

**Expected results:**

| Task | Lab tests |
| --- | --- |
| `test` | 4 Formatter + 1 ProjectBuilder = **5** |
| `functionalTest` | 3 TestKit tests = **3** |
| `check` | Includes both tasks per configuration. |

Reports with a separate task:

```text
build/reports/tests/test/index.html
build/test-results/test/
build/reports/tests/functionalTest/index.html
build/test-results/functionalTest/
```

Running the tasks once and then re-running with unchanged inputs can yield `UP-TO-DATE`. Do not interpret the absence of `passed` logs on the second run as tests disappearing.

### 12.3. JVM Test Suite plugin as another organizational choice

Modern Gradle versions support the JVM Test Suite DSL `testing { suites { ... } }` to define source sets, test targets, and dependencies at the suite level. For a plugin development project, ensure `gradlePlugin.testSourceSets` or corresponding metadata setup points to the **functional** suite.

Do not assume adding a suite named `functionalTest` automatically feeds `withPluginClasspath()` the plugin classes. The **plugin-under-test classpath metadata** and matching source set remain essential.

## 13. What environment does GradleRunner execute in?

### 13.1. Fixtures are isolated, but not a brand-new virtual machine

`GradleRunner` creates/builds inside a **fixture project directory** with separate TestKit Gradle user-home/test directories. It runs via the Tooling API, normally launching a dedicated Gradle Daemon for tests. By default it does not inherit `~/.gradle/gradle.properties`, local init scripts, or developer credentials.

However, fixtures can still be influenced by **JDK, OS, filesystem, environment variables, and toolchain installations**. Do not equate "isolation" with a 100% security sandbox or full network isolation.

### 13.2. Managing the filesystem and temporary directories

JUnit `@TempDir` gives each test its own fixture. If a test creates output files, assert paths **relative to `projectDir`** using Java NIO:

```java
Path output = projectDir.resolve("build/generated/message.txt");
assertTrue(Files.exists(output));
```

This is a **fragment** for a task producing file outputs; the lab's `greet` task only prints to stdout, so `build/generated/message.txt` does not exist. Do not add this assertion to the baseline without producing real output files.

TestKit offers `withTestKitDir(File)` when controlling runner storage is useful in CI. Never wipe the global Gradle User Home between tests; use temporary directories and clean up appropriately.

### 13.3. Parallel execution and Gradle Daemons

Many functional tests can spawn multiple Gradle invocations/daemons, costing more than pure unit tests. If CI runs low on RAM/CPU or interleaves logs:

- Tune TestKit suite/worker counts.
- Reduce redundant fixtures by grouping assertions in one build when sensible.
- Ensure tests never share a mutable directory.
- Never design tests that rely on execution order across test methods.
- Run functional tests in a separate CI stage while still requiring them for `check` or release gates.

### 13.4. When debugger breakpoints do not hit as expected

Plugin code in a fixture may execute in a **different Gradle process** from the JUnit test JVM. Thus a breakpoint inside `GreetingTask.printGreeting()` will not necessarily pause when debugging only the JUnit process.

TestKit supports:

```java
GradleRunner.create()
        .withProjectDir(projectDir.toFile())
        .withPluginClasspath()
        .withArguments("greet")
        .withDebug(true);
```

This is a **runner configuration fragment** for debugging, not a complete test. Use `withDebug(true)` when needed while understanding its effect on execution mode; do not enable it by default in CI builds. For straightforward functional bugs, `--stacktrace`, `--info`, and fixture output usually suffice.

## 14. Testing the plugin across multiple Gradle/JDK versions

A plugin may pass on the Gradle version that built it yet break when consumers run an older or newer release. TestKit lets you pick a specific version:

```java
GradleRunner.create()
        .withProjectDir(projectDir.toFile())
        .withPluginClasspath()
        .withGradleVersion("9.0")
        .withArguments("greet")
        .build();
```

This is a **fragment** assuming the fixture from section 8.2 exists. `9.0` is a real Gradle release; in CI, test the versions in your published **support matrix** rather than assuming "highest number is enough."

Notes:

1. TestKit may need to download the specified Gradle distribution if uncached.
2. The JVM running the fixture must be compatible with that Gradle distribution.
3. Plugin Java classes need a bytecode target compatible with the JVM running Gradle, not just the target JVM of the application configured by the plugin.
4. Gradle APIs evolve across versions; plugins relying on internal Gradle APIs carry high risk.
5. A change that builds on new Gradle yet breaks older Gradle requires direct testing rather than Java unit tests alone.
6. If consumers use Kotlin DSL, maintain at least one Kotlin DSL fixture `build.gradle.kts` alongside Groovy DSL fixtures whenever public plugin/extension DSLs target both.
7. When testing across OSes or JDK vendors, TestKit alone cannot emulate Windows/Linux or swap Java installations arbitrarily; the CI matrix must actually run on those environments.

**Do not pass literal `"9.x"` to `withGradleVersion`**: that is not a valid version. Pick an exact release, e.g., `"9.0"`, matching your support matrix.

## 15. Testing configuration cache, build cache, and incremental tasks

### 15.1. Configuration Cache

Task code can compile and run yet still violate the Configuration Cache if it captures live `Project` references or mutable Gradle model objects into the execution phase.

The lab intentionally writes:

```java
@TaskAction
public void printGreeting() {
    String text = GreetingFormatter.format(
            getRecipient().get());
    System.out.println(text);
}
```

This is a fragment of `GreetingTask`: the task action reads a Gradle-managed `Property<String>`, never calling `getProject()` or querying extensions at execution time.

A functional test can pass extra runner arguments:

```java
BuildResult result = GradleRunner.create()
        .withProjectDir(projectDir.toFile())
        .withPluginClasspath()
        .withArguments(
                "greet",
                "--configuration-cache",
                "--stacktrace")
        .build();
```

This is a **fragment** assuming `projectDir`/fixture already exists. It confirms a single run succeeds; to verify cache reuse, **run again** on the same fixture and inspect outputs/reports accordingly. Do not treat a single `BUILD SUCCESSFUL` as proof the entire plugin is configuration-cache safe across all tasks.

### 15.2. Build Cache

The Build Cache fits tasks with deterministic outputs, explicit input/output annotations, and no undeclared side effects. TestKit can pass `--build-cache`, verify generated files, and assert `TaskOutcome.FROM_CACHE`.

**Do not write a test expecting `FROM_CACHE` on `GreetingTask`**: it only logs to console, creates no output files, and is annotated `@DisableCachingByDefault`. To demonstrate `FROM_CACHE` properly, design a genuinely cacheable task with `@Input`, `@OutputFile`, and `@CacheableTask`, then run builds where cache entries are preserved, outputs are deleted cleanly, and inputs stay unchanged.

### 15.3. Incremental tests

`TaskOutcome.UP_TO_DATE` means Gradle determined task inputs/outputs did not change; it does **not** mean plugin code went untested, nor does it automatically prove build caching works. Functional tests checking re-execution on input changes must create fixture outputs and verify the task reruns when an input changes.

**Remember:** the `Configuration Cache` stores the configured task graph model, while the `Build Cache` stores task outputs. They are distinct mechanisms and must be tested separately.

## 16. Negative tests, edge cases, and test matrix

A production plugin should have a matrix covering at least:

| Case | Unit test | Functional TestKit |
| --- | --- | --- |
| Valid default value. | Format "Gradle". | Apply plugin, `greet` succeeds. |
| User extension override. | Format "Team". | `greeting { recipient.set('Team') }` and stdout. |
| Unicode. | Format "Việt Nam". | Add Unicode fixture if parsing/logging is a real requirement. |
| Empty/blank/null. | Assert exception/message. | Blank property fails task for the right reason. |
| Wrong plugin ID. | Meaningless in pure unit tests. | Fixture resolution reports plugin not found. |
| Plugin applied twice. | Can check in `ProjectBuilder`. | Fixture requests plugin via two paths, asserting idempotence. |
| Java/Gradle compatibility. | Java-only tests insufficient. | Cross-version runner/CI matrix. |
| Task input/output annotations. | Inspect metadata/API. | `validatePlugins` + TestKit/`GradleRunner`. |
| Caching behavior. | Logic determinism. | Output-producing task, `--build-cache`, and outcome. |
| Missing external plugin API. | Mocks can hide classpath gaps. | Fixture with real dependency resolution or local repo. |
| Plugin publication. | No. | Consumer fixture resolving from Maven local/staging repo as a published artifact. |

**Align test levels to goals:** do not spawn `GradleRunner` for every validator branch; equally, do not let one smoke build PASS replace thorough unit tests.

### 16.1. Testing missing plugin ID errors

If `gradlePlugin.plugins.greeting.id` changes to `example.hello` while the fixture still specifies `example.greeting`, TestKit will fail to resolve the old plugin ID.

Check:

- `gradlePlugin { plugins { ... id ... implementationClass ... } }`.
- `pluginDescriptors` output.
- `withPluginClasspath()` and fixture `plugins { }`.
- Do not modify Java `GreetingFormatter` for a plugin discovery failure.

### 16.2. Testing task configuration errors

If you delete `GreetingPlugin.getTasks().register("greet", ...)`, the `ProjectBuilder` test fails when `getByName("greet")` cannot find the task; the TestKit fixture fails because task `greet` does not exist. Both tests catch the bug at different levels; one is faster, the other closer to user experience.

### 16.3. Testing failure for the wrong reason

For negative tests, `buildAndFail()` **only** asserts that the build failed. If the fixture lacks a JDK, fails plugin resolution, or hits a blocked repository, the build fails too. Therefore always pair it with:

```java
assertTrue(result.getOutput()
        .contains("recipient must not be blank"));
assertEquals(TaskOutcome.FAILED,
        result.task(":greet").getOutcome());
```

This is a **fragment after obtaining `BuildResult result`**. The full code in section 8.2 calls `assertNotNull(result.task(":greet"))` before dereferencing.

## 17. Troubleshooting: why do unit tests PASS while TestKit FAILS?

| Symptom | Possible cause | How to investigate |
| --- | --- | --- |
| `Plugin [id: 'example.greeting'] was not found` | Plugin ID mismatch, missing `withPluginClasspath()`, or missing metadata. | Check Gradle plugin declaration, `pluginUnderTestMetadata`, fixture `plugins` block. |
| `InvalidPluginMetadataException` | Cannot find/read `plugin-under-test-metadata.properties` for TestKit. | Use `java-gradle-plugin`, correct test source set, `gradlePlugin.testSourceSets` if split. |
| `NoClassDefFoundError` / `ClassNotFoundException` | Missing plugin runtime dependency, `compileOnly` API, or missing classpath injection. | Separate compile vs. runtime graph; consider publishing to a local repo fixture for external plugins. |
| `ProjectBuilder` PASSES yet `greet` fails | `ProjectBuilder` only inspects configuration and does not run task actions. | Run TestKit `build()`, inspect stacktrace/task outcome. |
| `@TaskAction` is not called | Task not selected, skipped, or plugin registered a different task. | Check `withArguments("greet")`, `result.task(":greet")`, `--info`. |
| `No tests found` | Wrong JUnit API/engine, source set path, filter, or missing `useJUnitPlatform()`. | Inspect `src/test/java`, JUnit deps, `testCompileClasspath`/`testRuntimeClasspath`. |
| `TaskOutcome.UP_TO_DATE` instead of `SUCCESS` | Fixture/task outputs reused without executing action. | Review Gradle up-to-date model; use an isolated fixture or match expectation. |
| `TaskOutcome.FROM_CACHE` does not appear | Task not cacheable, missing outputs, or cache disabled. | Check `@CacheableTask`, `@OutputFile`, `--build-cache`. |
| `build()` throws when failure was expected | Test called the wrong runner method for negative case. | Use `buildAndFail()` and assert the cause. |
| Negative test PASSES for the wrong reason | Failure came from syntax or dependency resolution rather than validator. | Assert exact message and `TaskOutcome.FAILED` on the target task. |
| TestKit output differs in warnings/timing | Different Gradle/JDK/daemon/config; logs vary. | Assert markers/file contents and outcomes, not verbatim stdout. |
| TestKit fixture lacks plugin project's Maven Central | Fixture build is a separate project. | Add repositories to the fixture when it needs dependencies. |
| `ProjectBuilder` unit test using `getByName` fails | Task unregistered, plugin not applied, or wrong task name. | Apply the right plugin class; inspect `tasks.named` and plugin implementation. |
| `validatePlugins` reports task property errors | Missing `@Input`/`@Output`, invalid property type, undeclared task internals. | Fix typed task annotations/properties; do not disable validation wholesale. |
| Build fails with `UnsupportedClassVersionError` | Gradle Daemon JDK is too old for plugin bytecode. | Check `./gradlew --version`, Java release/toolchain, supported Gradle JVMs. |
| Java 17 `isBlank()` fails to compile | Compiler/API target below Java 11 or syntax error. | Use JDK 17+ compiler, `options.release=17`. |
| `GradleRunner` fixture script fails to parse | Java string generated invalid Groovy quotes/newlines. | Read the file inside `@TempDir` or log the fixture; check `\n`. |
| TestKit tests slow/hang | Network resolution, too many daemons, long tasks, or deadlock. | Isolate projects, limit parallelism, use `--info`, pin deps, set sensible timeouts. |
| TestKit debugger misses `TaskAction` | Build runs in a separate process from test JVM. | Use `withDebug(true)` when needed or inspect runner logs. |
| `functionalTest` does not exist | Created source set without registering `Test` task. | Configure `tasks.register('functionalTest', Test)` with proper classpath. |
| `withPluginClasspath()` fails after splitting source sets | Metadata still targets `test` or is missing for `functionalTest`. | Set `gradlePlugin { testSourceSets functionalTest }`, verify dependencies. |
| JUnit tests in `src/functionalTest/java` missing from `test` | Source sets were intentionally separated by design. | Run `functionalTest` and inspect its separate reports. |
| Offline CI fails | Gradle Wrapper/JUnit/plugin dependencies not cached. | Pre-seed dependencies, allow approved repository access; `--offline` does not conjure JARs. |
| IDE runs tests differently from CLI | Different Gradle distribution, TestKit metadata, or Java runner. | Run `./gradlew assemble test` from Wrapper; inspect IDE Gradle settings. |

### 17.1. Seven-step diagnostic workflow

1. **Check JDK/Gradle:** `./gradlew --version`, Java compiler, and pinned wrapper distribution?
2. **Check plugin registration:** `gradlePlugin.plugins.greeting.id` and `implementationClass` match the Java package/class?
3. **Check source/test frameworks:** JUnit Jupiter API, engine, Launcher, and `useJUnitPlatform()`.
4. **Run pure unit tests first:** if the formatter is wrong, fix pure Java logic before debugging `GradleRunner`.
5. **Run the `ProjectBuilder` test:** confirm task/extension registration and wiring.
6. **Run TestKit with `--stacktrace`:** inspect generated fixture files, plugin ID, `BuildResult` output, and task outcomes.
7. **Run `validatePlugins` / cache/version matrix tests** when issues involve task metadata or Gradle compatibility.

Diagnostic commands:

```bash
./gradlew --version
./gradlew clean test --console=plain
./gradlew test --tests example.plugin.GreetingFormatterTest
./gradlew test --tests example.plugin.GreetingPluginConfigurationTest
./gradlew test --tests example.plugin.GreetingPluginFunctionalTest
./gradlew validatePlugins --console=plain
./gradlew -q dependencies --configuration testRuntimeClasspath
```

If the build fails on dependency resolution, read the exact repository/version error rather than editing `GreetingTask` blindly.

## 18. Test quality and CI for plugin projects

A plugin is **build logic executed inside the build environment**, often before the consumer's own application code runs. Quality gates should therefore go beyond "does the JAR compile."

**Recommended pipeline:**

1. Pin the Gradle Wrapper and Java toolchain/Gradle JVM requirements.
2. Run `compileJava` for the plugin and generate plugin descriptors/metadata.
3. Run **unit tests** for pure Java logic and `ProjectBuilder`.
4. Run **TestKit functional tests** for success, configuration overrides, and validation failures.
5. Run **`validatePlugins`** to catch task input/output/annotation problems.
6. Where relevant, run Configuration Cache functional tests and cacheable-task tests.
7. Test the support matrix for committed Gradle/JDK versions.
8. Include at least one consumer smoke project/composite test; if publishing the plugin, verify **published marker resolution** in a fixture.
9. Archive JUnit XML/HTML reports, Gradle logs, and fixture diagnostics on failures.
10. Release/publish artifacts only after all required gates PASS.

With the baseline lab, one command runs the suite:

```bash
./gradlew clean check --console=plain
```

Because the Java plugin attaches `test` to `check` by default, this runs **8 JUnit tests** (unless you applied the split source-set option). The plugin development plugin also provides plugin validation tasks; to ensure validation runs before release, invoke explicitly:

```bash
./gradlew check validatePlugins --console=plain
```

Do not assume `check` automatically includes **every custom `functionalTest` suite** if you only created a source set. Section 12 explicitly adds `check.dependsOn(functionalTest)` for the split setup.

### 18.1. Test naming and report separation

Choose clear names:

- `GreetingFormatterTest` — pure unit logic.
- `GreetingPluginConfigurationTest` — `ProjectBuilder` configuration test.
- `GreetingPluginFunctionalTest` — TestKit build behavior.
- An independent `functionalTest` suite if CI wants separate reports and cadence.

Split tests by **behavior type and cost**, not merely because a class name contains `Functional`. Functional tests incur fixture setup and teardown; keeping all tests in `test` lets `./gradlew test` run everything cleanly as in the baseline.

### 18.2. Security and isolation

TestKit is not an absolute security sandbox. Plugin code runs inside the fixture's Gradle process and can read the filesystem/network under the CI account's permissions. Never execute unreviewed plugin sources on CI runners holding sensitive secrets. Fixtures should use fake credentials, temporary directories, stub services, and approved repository policies. Avoid writing into shared directories or `~/.gradle` unless explicitly required.

### 18.3. Never claim "tests ran" from reading source alone

A tutorial article states **expected results** based on the source code. In real projects, report tests as "PASS" only after actually running Gradle and inspecting the reports. `TaskOutcome.SUCCESS` in test code is an **expected assertion**, not proof CI ran the command.

## 19. Practice exercises

**Exercise 1 — Pure logic:** Add a test asserting `GreetingFormatter.format("Alice")` returns `Hello, Alice!`. Why is `GradleRunner` unnecessary? Because `format` does not depend on the Gradle API.

**Exercise 2 — Error handling:** Add a unit test asserting `format("  ")` throws `IllegalArgumentException` with the right message. Do you need a `build.gradle` fixture to test a pure function? No.

**Exercise 3 — ProjectBuilder:** Add an assertion that `task.getGroup()` equals `demo`. What remains unproved? The task action has not actually executed.

**Exercise 4 — Plugin ID:** Change the ID in `gradlePlugin.plugins.greeting` to `example.salutation` while leaving the fixture on `example.greeting`. Which phase fails in TestKit? Plugin resolution; update the ID in the fixture.

**Exercise 5 — Default functional test:** Use `GradleRunner` to apply the plugin and run `greet`, asserting `Hello, Gradle!` and `TaskOutcome.SUCCESS`.

**Exercise 6 — Extension override:** In the fixture add `greeting { recipient.set('Team') }`. Why does the task receive `Team` even though it was registered earlier? Because the task input's convention reads from the managed extension property.

**Exercise 7 — Negative test:** Set `recipient.set('   ')`, use `buildAndFail()`, and assert task `FAILED` with message `recipient must not be blank`. Why is calling `buildAndFail()` alone insufficient? The build could have failed for an unrelated reason.

**Exercise 8 — TestKit metadata:** Remove `withPluginClasspath()` from the runner. Why does the fixture's plugin ID fail to resolve? The plugin is unpublished, so the fixture cannot see the test process's plugin classes automatically.

**Exercise 9 — GradleRunner vs. ProjectBuilder:** Name three things `ProjectBuilder` can do and three things requiring `GradleRunner`. Hint: inspect extension/task registration vs. executing real tasks, inspecting `TaskOutcome`, and verifying build failures.

**Exercise 10 — Reports:** Run only `GreetingFormatterTest` via `--tests`; why does the HTML report omit the 3 TestKit cases? Because the name filter selected a subset.

**Exercise 11 — Separate suite:** Move `GreetingPluginFunctionalTest.java` into `src/functionalTest/java` and add the config from section 12. Run `test` and `functionalTest`. Expect **5** and **3** tests respectively, provided sources were moved without duplication.

**Exercise 12 — Caching:** Try adding `--build-cache` for task `greet`. Why shouldn't you expect `FROM_CACHE`? The task only logs to console, disables caching, and produces no output file.

**Exercise 13 — Version matrix:** Use `withGradleVersion("9.0")` and run the fixture. Which pieces may need network access and a matching JDK? The Gradle distribution, plugin dependencies, and Java runtime.

**Exercise 14 — Configuration Cache:** Test `--configuration-cache` with the fixture. Why must a live `Project` never be stored inside a task action? The Configuration Cache requires task execution state to be Gradle-managed and safely serializable.

**Exercise 15 — CI:** Build a pipeline covering unit tests, TestKit functional tests, `validatePlugins`, sample consumer, and reports. Why isn't `./gradlew jar` alone enough to authorize publishing?

### Quick self-check

1. **Do unit tests of Java logic require TestKit?** No.
2. **Does ProjectBuilder run a full Gradle build?** No.
3. **Does GradleRunner run a real build?** Yes, via the Tooling API.
4. **Does `java-gradle-plugin` integrate TestKit?** Yes.
5. **What does `withPluginClasspath()` do?** Puts the plugin-under-test onto the fixture's plugin classpath.
6. **Which plugin DSL does the fixture use?** `plugins { id 'example.greeting' }`.
7. **When is `build()` used?** When the build is expected to succeed.
8. **When is `buildAndFail()` used?** When the build is expected to fail.
9. **What does `TaskOutcome.SUCCESS` mean?** The task executed successfully.
10. **What does `TaskOutcome.FAILED` mean?** The task failed.
11. **Does `TaskOutcome.FROM_CACHE` happen automatically for a console-only task?** No, per the lab.
12. **What does `@Input` mark?** A task input property.
13. **What benefit does managed `Property<String>` give?** Gradle manages values/providers/lazy wiring.
14. **What is `@TempDir` for?** Giving each test an isolated fixture directory.
15. **Does a TestKit fixture share the plugin project's `build.gradle`?** No.
16. **How many JUnit tests are in the baseline?** 8: 4 + 1 + 3.
17. **Do you need to publish the plugin before running TestKit?** No, when using automatic classpath injection.
18. **Does `validatePlugins` replace functional tests?** No.
19. **Is Configuration Cache the same as Build Cache?** No.
20. **When must you pay attention to `gradlePlugin.testSourceSets`?** When functional tests reside in a custom source set.

## 20. Official documentation

- **Gradle — Testing Build Logic with TestKit:** `GradleRunner`, `withPluginClasspath()`, `build()`/`buildAndFail()`, test fixture isolation, cross-version testing, caching/debug: https://docs.gradle.org/current/userguide/test_kit.html
- **Gradle — Testing Gradle Plugins:** unit/`ProjectBuilder` vs. functional testing, selecting layers, and configuring test suites: https://docs.gradle.org/current/userguide/testing_gradle_plugins.html
- **Gradle — Gradle Plugin Development Plugin:** `java-gradle-plugin`, `gradleTestKit()`, `pluginDescriptors`, `pluginUnderTestMetadata`, `validatePlugins`: https://docs.gradle.org/current/userguide/java_gradle_plugin.html
- **Gradle — ProjectBuilder API:** https://docs.gradle.org/current/javadoc/org/gradle/testfixtures/ProjectBuilder.html
- **Gradle — GradleRunner API:** https://docs.gradle.org/current/javadoc/org/gradle/testkit/runner/GradleRunner.html
- **Gradle — Test task / JUnit Platform:** `useJUnitPlatform()`, reports, filters: https://docs.gradle.org/current/userguide/java_testing.html
- **Gradle — Implementing Custom Tasks:** managed task properties, `@Input`, `@TaskAction`, validation: https://docs.gradle.org/current/userguide/implementing_custom_tasks.html
- **Gradle — Task Configuration Avoidance:** `tasks.register`, `configureEach`: https://docs.gradle.org/current/userguide/task_configuration_avoidance.html
- **Gradle — Configuration Cache:** build logic execution state restrictions: https://docs.gradle.org/current/userguide/configuration_cache.html
- **Gradle — Build Cache / Cacheable Tasks:** `@CacheableTask`, task outputs, and cache behavior: https://docs.gradle.org/current/userguide/build_cache.html
- **JUnit 5.11.4 User Guide:** JUnit Jupiter `@Test`, assertions, `@TempDir`: https://docs.junit.org/5.11.4/user-guide/

**Conclusion:** A solid Gradle plugin needs **unit tests** for pure logic, **ProjectBuilder tests** for registration/configuration, and **Gradle TestKit functional tests** to prove the plugin applies and runs inside a real Gradle consumer build. `java-gradle-plugin` generates plugin descriptors and TestKit metadata; `GradleRunner.withPluginClasspath()` lets fixtures resolve the local plugin via `plugins { }` without publishing. Use `build()` for success, `buildAndFail()` for expected failures, assert both outputs and `TaskOutcome`, distinguish caching modes, and keep fixtures independent. As plugins grow, split out a `functionalTest` source set/task, wire it into `check`, and test across a Gradle/JDK matrix alongside `validatePlugins` before releasing.
