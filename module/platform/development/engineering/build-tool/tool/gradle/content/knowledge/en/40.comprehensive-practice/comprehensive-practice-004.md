# Developing an Internal Plugin with Extensions, Custom Tasks, and TestKit in Gradle

## 1. Practice Objectives

When multiple Java projects have to repeat a `build.gradle.kts` snippet to generate documentation, enforce rules, generate source code, or package to organizational standards, copying tasks from repository to repository causes version drift, makes testing hard, and complicates governance. An **internal binary Gradle plugin** turns build logic into a product with its own ID, version, configuration API, tasks, test suite, and release lifecycle.

This lesson builds a practical plugin named `dev.example.hello-report`, version `1.0.0`, written in **Java 17**, using **Gradle Kotlin DSL** for configuration and consumption. The plugin provides:

- A `greeting` extension so consumer builds can configure `salutation` and `recipient`.
- A custom task `generateGreeting` that creates `build/generated/greeting.txt`.
- A task declaring `@Input` and `@OutputFile`, annotated with `@CacheableTask` because identical inputs always produce identical bytes.
- Default values via `Property.convention(...)`, wiring extension→task with a Provider rather than calling `get()` during configuration.
- Unit tests verifying pure Java logic without depending on Gradle.
- Functional tests using **Gradle TestKit**, using `GradleRunner` to run a real Gradle build in a temporary directory with `withPluginClasspath()`, checking `TaskOutcome` and file contents.
- Tests for configuration errors, incremental up-to-date behavior, test publishing to a local Maven folder, and a consumer applying the plugin via `plugins { id(...) version ... }`.
- Checklists for Configuration Cache, Build Cache correctness, TestKit compatibility matrices, plugin validation, and internal release processes.

The lesson also distinguishes **build logic running within one repository** from **plugins reused across multiple repositories**, and clearly marks extension snippets that do not belong to the standalone runnable lab.

### Expected result in the consumer

~~~kotlin
plugins {
    base
    id("dev.example.hello-report") version "1.0.0"
}

greeting {
    salutation.set("Xin chào")
    recipient.set("Ada")
}
~~~

Running the task creates the file with **exact contents** (UTF-8, with a trailing newline):

~~~text
Xin chào, Ada!
~~~

On the console, Gradle may additionally print `> Task :generateGreeting`, `BUILD SUCCESSFUL`, `UP-TO-DATE`, or `FROM-CACHE` depending on prior builds. This is the **output file content**, not a fixed full terminal transcript.

## 2. Choosing the Right Way to Package Build Logic

| Approach | Best suited when | Key considerations |
| --- | --- | --- |
| Task directly in `build.gradle.kts` | A short task used by one build only. | Hard to reuse and test independently; bloats build scripts. |
| `buildSrc` | Logic shared within a single build needing automatic visibility. | Build logic becomes part of the build classpath; changes can invalidate config/caches across many projects. |
| Included build `build-logic` | Conventions/plugins shared in a monorepo, versioned alongside source. | Needs `pluginManagement { includeBuild(...) }` when consumed via Plugin DSL. |
| Binary plugin published to internal Maven | Shared across multiple repositories/teams needing SemVer and independent releases. | Must maintain API/compatibility, plugin marker publications, and publish permissions. |
| Gradle Plugin Portal | Plugins intended for public distribution. | Unnecessary for internal plugins; has its own Plugin Publish workflow. |

The plugin in this lesson is a **binary project plugin**: a Java class implementing `Plugin<Project>` packaged as a JAR. It is **not** a Settings plugin `Plugin<Settings>`, not a script plugin `apply(from = "...")`, and not a Java application run by consumer builds with `java -jar`.

### Three-layer architecture

~~~text
Consumer build.gradle.kts
  |
  | plugins { id("dev.example.hello-report") version "1.0.0" }
  | greeting { recipient.set("Ada") }
  v
HelloReportPlugin implements Plugin<Project>
  |
  +--> extensions.create("greeting", GreetingExtension.class)
  |       recipient: Property<String>
  |       salutation: Property<String>
  |       conventions: "World", "Hello"
  |
  +--> tasks.register("generateGreeting", GenerateGreetingTask.class)
          |
          +--> @Input recipient <- extension.recipient
          +--> @Input salutation <- extension.salutation
          +--> @OutputFile reportFile <- build/generated/greeting.txt
          |
          v
          @TaskAction
          GreetingText.render(...) -> UTF-8 output file
~~~

**Important boundaries:**
- `Plugin.apply(Project)` only sets up the model: extensions, conventions, and registering/wiring tasks. **Never** write output files or make network calls inside `apply`.
- The extension represents **public configuration**, not a place to perform side effects.
- The custom task executes work inside `@TaskAction`, and every piece of data affecting output is declared via annotated properties.
- `GradleRunner` runs the consumer build like a “real user”, rather than just calling a Java method directly.

## 3. Plugin ID, Implementation Class, and Gradle Plugin Metadata

In `gradlePlugin { plugins { create(...) { ... } } }`:

| Component | Example | Meaning |
| --- | --- | --- |
| Plugin ID | `dev.example.hello-report` | Name the consumer uses in the `plugins` DSL. |
| Plugin declaration name | `helloReport` | Internal name of the declaration inside `gradlePlugin.plugins`. |
| Implementation class | `dev.example.gradle.HelloReportPlugin` | Java class Gradle loads and invokes `apply(Project)` on. |
| Main Maven coordinates | `dev.example.build:internal-greeting-plugin:1.0.0` | JAR containing the implementation. |
| Plugin marker coordinates | `dev.example.hello-report:dev.example.hello-report.gradle.plugin:1.0.0` | Metadata allowing Plugin DSL to locate the implementation via a Maven repository. |
| Task name | `generateGreeting` | Task path in a project that applied the plugin. |
| Extension name | `greeting` | DSL block for consumers. |

**A Plugin ID is not a Maven artifact name**. When combining `java-gradle-plugin` and `maven-publish`, Gradle automatically generates the main `pluginMaven` publication and a marker publication per declaration. Do not assume that merely publishing the JAR via `jar` or `publishToMavenLocal` suffices for Plugin DSL to resolve the ID in every environment.

`java-gradle-plugin` also provides:
- Generating plugin descriptors in `META-INF/gradle-plugins/<plugin-id>.properties` with `implementation-class=...`.
- Adding the compile-only Gradle API dependency required for plugin implementation.
- Adding `gradleTestKit()` to test dependencies.
- Generating `pluginUnderTestMetadata` for `GradleRunner.withPluginClasspath()`.
- Creating `validatePlugins` to catch invalid task property declarations.
- Configuring publications as above when combined with `maven-publish`.

You do not need to manually create the plugin descriptor resource when using `gradlePlugin.plugins` properly.

## 4. Independent Lab Structure with Publisher and Consumer

~~~text
internal-plugin-lab/
├── plugin/
│   ├── gradlew
│   ├── gradlew.bat
│   ├── gradle/wrapper/...
│   ├── settings.gradle.kts
│   ├── build.gradle.kts
│   └── src/
│       ├── main/java/dev/example/gradle/
│       │   ├── GreetingText.java
│       │   ├── GreetingExtension.java
│       │   ├── GenerateGreetingTask.java
│       │   └── HelloReportPlugin.java
│       └── test/java/dev/example/gradle/
│           ├── GreetingTextTest.java
│           └── HelloReportPluginFunctionalTest.java
└── consumer/
    ├── settings.gradle.kts
    └── build.gradle.kts
~~~

Paths in commands use either `plugin/` or `consumer/` as the working directory per section. **The plugin build and consumer build are two separate Gradle builds**, not one multi-project build. The consumer uses a local Maven repository created earlier by the plugin project, simulating how another repository fetches an internal plugin.

Environment requirements:
- A valid Gradle Wrapper committed in `plugin/`, using a Gradle version supporting Java 17 and the APIs in this lesson; run/test with your organization's current Gradle version.
- JDK 17 present or a Gradle toolchain resolver configured to provision the JDK.
- Ability to download JUnit Jupiter 5.11.4 from Maven Central on the first test run.
- Windows uses `.\gradlew.bat`; Unix/macOS uses `./gradlew`.
- `maven-publish` in the lab writes only to a local directory; no Maven server or release credentials are needed.

### Plugin `plugin/settings.gradle.kts`

~~~kotlin
rootProject.name = "internal-greeting-plugin"
~~~

`rootProject.name` sets the main module name in the Maven publication, distinct from plugin ID `dev.example.hello-report`. This lets you verify both the **main artifact** and the **plugin marker** when publishing.

## 5. Complete `plugin/build.gradle.kts`

~~~kotlin
plugins {
    `java-gradle-plugin`
    `maven-publish`
}

group = "dev.example.build"
version = "1.0.0"

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
}

gradlePlugin {
    plugins {
        create("helloReport") {
            id = "dev.example.hello-report"
            implementationClass = "dev.example.gradle.HelloReportPlugin"
            displayName = "Internal Hello Report Plugin"
            description = "Creates a deterministic greeting report"
        }
    }
}

dependencies {
    // java-gradle-plugin already provides Gradle API and gradleTestKit().
    testImplementation(platform("org.junit:junit-bom:5.11.4"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.test {
    useJUnitPlatform()
}

publishing {
    repositories {
        maven {
            name = "localStaging"
            url = uri(layout.buildDirectory.dir("local-repo"))
        }
    }
}
~~~

**Why not add `implementation(gradleApi())` and `testImplementation(gradleTestKit())`?** `java-gradle-plugin` already supplies the API classpath and TestKit conventions per Gradle 9.x documentation; adding them again is unnecessary for the lab. The JUnit framework still must be declared explicitly.

**Why include `maven-publish`?** To test internal publication without setting up a real repository. `java-gradle-plugin` only auto-creates plugin marker Maven publications when `maven-publish` is also present. Auto-created publications are generated at the end of the configuration phase; do not manually define another `MavenPublication` named `pluginMaven` which would produce duplicate JARs.

**Why not apply `java` separately?** `java-gradle-plugin` automatically applies the Java Library plugin. The plugin build's Java toolchain compiles task/plugin sources with a Java 17 compiler.

**What is not covered here?** Remote publishing credentials, signing, SBOM, CI tag gates, and source compatibility matrices needed for production. These are discussed at the end of the lesson; the local lab does not pretend to have an internal server.

## 6. Pure Java Logic: Easy to Test Without Gradle

File `plugin/src/main/java/dev/example/gradle/GreetingText.java`:

~~~java
package dev.example.gradle;

public final class GreetingText {
    private GreetingText() {
    }

    public static String render(String salutation, String recipient) {
        if (recipient == null || recipient.isBlank()) {
            throw new IllegalArgumentException(
                "recipient must not be blank"
            );
        }
        if (salutation == null || salutation.isBlank()) {
            throw new IllegalArgumentException(
                "salutation must not be blank"
            );
        }

        return salutation + ", " + recipient + "!\n";
    }

    public static void main(String[] args) {
        String recipient = args.length > 0 ? args[0] : "World";

        System.out.print(render("Hello", recipient));
        System.out.println("ARG_COUNT=" + args.length);
    }
}
~~~

`String.isBlank()` is available in Java 17. `render` is a pure function: identical input strings yield **identical UTF-8 text content** (Unicode strings in Java), independent of clock, randomness, environment, or workspace path. A fixed `\n` is used so the report has consistent bytes across Windows and Unix.

### Independent verification with `javac` and `java`

From the `plugin/` directory, on Linux/macOS:

~~~bash
mkdir -p build/manual-classes

javac -encoding UTF-8 \
  -d build/manual-classes \
  src/main/java/dev/example/gradle/GreetingText.java

java -cp build/manual-classes \
  dev.example.gradle.GreetingText Ada
~~~

Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force build/manual-classes | Out-Null

javac -encoding UTF-8 -d build/manual-classes src/main/java/dev/example/gradle/GreetingText.java

java -cp build/manual-classes dev.example.gradle.GreetingText Ada
~~~

**Exact Java stdout:**

~~~text
Hello, Ada!
ARG_COUNT=1
~~~

There are no `Gradle` logs when invoking Java main manually. Only `GreetingText.java` can be compiled with a standalone `javac` command like this; `GreetingExtension`, `GenerateGreetingTask`, and `HelloReportPlugin` require the Gradle API classpath and must be compiled using the Gradle Wrapper and `java-gradle-plugin`.

## 7. Java Extension: Public Configuration with Defaults and Providers

File `plugin/src/main/java/dev/example/gradle/GreetingExtension.java`:

~~~java
package dev.example.gradle;

import org.gradle.api.provider.Property;

public abstract class GreetingExtension {
    public abstract Property<String> getSalutation();
    public abstract Property<String> getRecipient();
}
~~~

Gradle generates the implementation for abstract managed property getters when the extension is created via `ExtensionContainer.create(...)`. There is no need to write a constructor accepting `ObjectFactory` or mutable string fields for a simple extension like this lab.

Consumers use the DSL:

~~~kotlin
greeting {
    salutation.set("Xin chào")
    recipient.set("Ada")
}
~~~

Both properties are **Gradle `Property<String>`**, not plain Java Bean `setSalutation(String)` setters. Using the Provider API enables:
- Plugin-supplied defaults via `convention`.
- Consumer overrides via `set(...)`.
- Chaining from `providers.gradleProperty(...)` or `providers.environmentVariable(...)`.
- Deferring value evaluation until task execution, supporting configuration cache and incremental builds.
- Fingerprinting task inputs via annotations on the task type.

**Do not annotate extension properties with `@Input` thinking the task tracks inputs automatically**. The task must declare its own `@Input`; the extension only supplies configuration data. Managed properties on an extension also do not perform execution work by themselves.

### How `convention` differs from `set`

- `property.convention("World")` sets a default used when the consumer has not set an override.
- `property.set("Ada")` is the consumer's explicit value.
- `task.getRecipient().set(extension.getRecipient())` is a **Provider link**, not reading the value immediately.
- `task.getRecipient().set(extension.getRecipient().get())` reads the value **eagerly at configuration time** and can miss overrides or later env/config values; avoid this approach.
- Use `finalizeValueOnRead`/`disallowChanges` only when the plugin's configuration lifecycle contract truly requires it; do not lock the extension too early and prevent consumers from configuring it.

## 8. Custom Task: Declaring Inputs/Outputs and Doing I/O Only on Execution

File `plugin/src/main/java/dev/example/gradle/GenerateGreetingTask.java`:

~~~java
package dev.example.gradle;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import org.gradle.api.DefaultTask;
import org.gradle.api.GradleException;
import org.gradle.api.file.RegularFileProperty;
import org.gradle.api.provider.Property;
import org.gradle.api.tasks.CacheableTask;
import org.gradle.api.tasks.Input;
import org.gradle.api.tasks.OutputFile;
import org.gradle.api.tasks.TaskAction;

@CacheableTask
public abstract class GenerateGreetingTask extends DefaultTask {

    @Input
    public abstract Property<String> getSalutation();

    @Input
    public abstract Property<String> getRecipient();

    @OutputFile
    public abstract RegularFileProperty getReportFile();

    @TaskAction
    public void writeReport() {
        String text = GreetingText.render(
            getSalutation().get(),
            getRecipient().get()
        );

        Path destination = getReportFile()
            .get().getAsFile().toPath();

        try {
            Files.createDirectories(destination.getParent());
            Files.writeString(
                destination,
                text,
                StandardCharsets.UTF_8
            );
        } catch (IOException cause) {
            throw new GradleException(
                "Failed to write greeting report",
                cause
            );
        }
    }
}
~~~

### Explanation of annotations

| Element | What does Gradle use it for? |
| --- | --- |
| `@CacheableTask` | Allows the Build Cache to store/restore outputs when the task is eligible. |
| `@Input` | Marks `salutation` and `recipient` as data affecting output bytes. |
| `@OutputFile` | Tells Gradle which file is produced so it can check up-to-date/store/restore. |
| `RegularFileProperty` | Provider-based type for a single output file, not a raw string path. |
| `@TaskAction` | Method run only when task execution is actually required. |
| `Files.writeString(..., UTF_8)` | Stable output bytes, independent of platform default charset. |

**Why is the task cacheable?** Given the same task implementation and two input strings, `GreetingText.render` produces the exact same text, the file path is under `build/`, and there is no network access, timestamp, or randomness. There are no other side effects. If the task later reads HTTP, system clock, Git HEAD, environment variables, or another file, those **must be declared as inputs** or caching must be disabled if determinism cannot be guaranteed.

**Why not call `getProject()` inside `writeReport`?** The Project model is a configuration-time API and generally must not be accessed during task execution if Configuration Cache compatibility is desired. The task action only accesses annotated task properties and Java I/O. Only `apply` below uses `Project` to register the task and set conventions.

### Up-to-date checks and Build Cache

- The first time the task runs, its outcome is normally `SUCCESS`.
- The second time in the same workspace with unchanged inputs and output: normally `UP-TO-DATE`.
- After `clean` with `--build-cache` enabled, if a valid cache entry exists, the task can be `FROM-CACHE`.
- If the output is modified/deleted or a property changes, the task must re-run or use another entry.
- `--no-build-cache` only disables Build Cache for task outputs; up-to-date checks still operate.
- `--rerun-tasks` forces actions to run for diagnostics; it should not be the default in every CI run.
- `@CacheableTask` does not guarantee a cache hit: it also depends on the cache key, full inputs/outputs contract, Gradle cache enablement, and task validation.

## 9. Plugin Implementation: Registering a Lazy Task and Wiring Extension→Task

File `plugin/src/main/java/dev/example/gradle/HelloReportPlugin.java`:

~~~java
package dev.example.gradle;

import org.gradle.api.Plugin;
import org.gradle.api.Project;

public final class HelloReportPlugin implements Plugin<Project> {

    @Override
    public void apply(Project project) {
        GreetingExtension extension = project.getExtensions()
            .create("greeting", GreetingExtension.class);

        extension.getSalutation().convention("Hello");
        extension.getRecipient().convention("World");

        project.getTasks().register(
            "generateGreeting",
            GenerateGreetingTask.class,
            task -> {
                task.setGroup("documentation");
                task.setDescription(
                    "Writes a deterministic greeting report"
                );

                task.getSalutation().set(
                    extension.getSalutation()
                );
                task.getRecipient().set(
                    extension.getRecipient()
                );
                task.getReportFile().convention(
                    project.getLayout()
                        .getBuildDirectory()
                        .file("generated/greeting.txt")
                );
            }
        );
    }
}
~~~

**Line-by-line breakdown:**

1. `Plugin<Project>` indicates the plugin applies to a project, whether root or subproject.
2. `extensions.create("greeting", GreetingExtension.class)` registers a Gradle-managed extension.
3. `convention("Hello")`/`convention("World")` provide defaults without blocking overrides.
4. `tasks.register(...)` returns a `TaskProvider` and avoids eagerly creating/configuring the task unnecessarily; do not use `tasks.create(...)`.
5. The two `set(extension.getX())` calls maintain a **Provider link**, picking up consumer configuration-phase updates and fingerprinting accurately when the task executes.
6. `layout.buildDirectory.file(...)` produces a `Provider<RegularFile>`; do not hardcode `project.getBuildDir()` or absolute paths.
7. Never call `task.getRecipient().get()` inside `apply`, never open files, resolve dependencies/network, or launch processes.
8. Do not force every project to apply the `java` plugin, because this task only writes a text file. If a plugin needs Java extensions/tasks, consider applying `java-base` or reacting when the Java plugin appears; **do not apply unexpected plugins**.

### Applying the plugin in a subproject

If a multi-project build applies the plugin in `:service`, the task path is `:service:generateGreeting` and the output file is under `service/build/generated/greeting.txt`; if applied at root, the task is `:generateGreeting`. `tasks.register` does not automatically create the task in all subprojects.

**Do not use `allprojects { apply(plugin = "...") }` as a default policy**; apply plugins deliberately via convention plugins or individual subprojects. Likewise, do not create tasks across all modules when the plugin is applied only at root.

## 10. Unit Tests for Pure Java Logic

File `plugin/src/test/java/dev/example/gradle/GreetingTextTest.java`:

~~~java
package dev.example.gradle;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class GreetingTextTest {

    @Test
    void rendersExactBytesContract() {
        assertEquals(
            "Hello, Ada!\n",
            GreetingText.render("Hello", "Ada")
        );
    }

    @Test
    void rejectsBlankRecipient() {
        assertThrows(
            IllegalArgumentException.class,
            () -> GreetingText.render("Hello", "  ")
        );
    }

    @Test
    void rejectsBlankSalutation() {
        assertThrows(
            IllegalArgumentException.class,
            () -> GreetingText.render(" ", "Ada")
        );
    }
}
~~~

Unit tests run fast without creating a Gradle project fixture. They verify the algorithm and validation; they **do not** prove Gradle registered the extension/task properly, that the plugin ID resolves, or that the report file is actually created. For that, use TestKit.

## 11. Functional Tests: Running a Real Gradle Build with TestKit

Gradle TestKit provides `GradleRunner` to execute builds in a temporary directory and check task outcomes and file outputs. When using `java-gradle-plugin`:
- `pluginUnderTestMetadata` is generated so TestKit knows the plugin classpath.
- `withPluginClasspath()` injects the classpath automatically without publishing the plugin to local Maven first.
- In the test fixture, apply the ID via **`plugins { id("dev.example.hello-report") }`**, rather than `apply(plugin = "...")`, when testing the auto-injection convention.
- Executes via real Gradle using an isolated project fixture; this is a functional/integration test of the plugin, not just invoking a Java class.

### 11.1. Complete `HelloReportPluginFunctionalTest.java`

File `plugin/src/test/java/dev/example/gradle/HelloReportPluginFunctionalTest.java`:

~~~java
package dev.example.gradle;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

import org.gradle.testkit.runner.BuildResult;
import org.gradle.testkit.runner.GradleRunner;
import org.gradle.testkit.runner.TaskOutcome;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class HelloReportPluginFunctionalTest {

    @TempDir
    Path projectDir;

    private void fixture(String buildScript) throws IOException {
        Files.writeString(
            projectDir.resolve("settings.gradle.kts"),
            "rootProject.name = \"fixture\"\n",
            StandardCharsets.UTF_8
        );

        Files.writeString(
            projectDir.resolve("build.gradle.kts"),
            buildScript,
            StandardCharsets.UTF_8
        );
    }

    private GradleRunner runner(String... requestedTasks) {
        List<String> args = new ArrayList<>(
            Arrays.asList(requestedTasks)
        );

        args.add("--no-build-cache");
        args.add("--no-configuration-cache");
        args.add("--stacktrace");

        return GradleRunner.create()
            .withProjectDir(projectDir.toFile())
            .withArguments(args)
            .withPluginClasspath();
    }

    private Path reportPath() {
        return projectDir.resolve(
            "build/generated/greeting.txt"
        );
    }

    @Test
    void defaultExtensionValuesCreateReport() throws IOException {
        fixture(
            "plugins { id(\"dev.example.hello-report\") }\n"
        );

        BuildResult result = runner("generateGreeting").build();

        assertEquals(
            TaskOutcome.SUCCESS,
            result.task(":generateGreeting").getOutcome()
        );
        assertEquals(
            "Hello, World!\n",
            Files.readString(
                reportPath(),
                StandardCharsets.UTF_8
            )
        );
    }

    @Test
    void configuredExtensionChangesTaskOutput() throws IOException {
        fixture(
            "plugins { id(\"dev.example.hello-report\") }\n"
            + "greeting {\n"
            + "    salutation.set(\"Xin chào\")\n"
            + "    recipient.set(\"Ada\")\n"
            + "}\n"
        );

        BuildResult result = runner("generateGreeting").build();

        assertEquals(
            TaskOutcome.SUCCESS,
            result.task(":generateGreeting").getOutcome()
        );
        assertEquals(
            "Xin chào, Ada!\n",
            Files.readString(
                reportPath(),
                StandardCharsets.UTF_8
            )
        );
    }

    @Test
    void secondRunIsUpToDate() throws IOException {
        fixture(
            "plugins { id(\"dev.example.hello-report\") }\n"
        );

        runner("generateGreeting").build();

        BuildResult second = runner("generateGreeting").build();

        assertEquals(
            TaskOutcome.UP_TO_DATE,
            second.task(":generateGreeting").getOutcome()
        );
        assertEquals(
            "Hello, World!\n",
            Files.readString(
                reportPath(),
                StandardCharsets.UTF_8
            )
        );
    }

    @Test
    void blankRecipientFailsTheBuild() throws IOException {
        fixture(
            "plugins { id(\"dev.example.hello-report\") }\n"
            + "greeting { recipient.set(\"  \") }\n"
        );

        BuildResult result = runner("generateGreeting")
            .buildAndFail();

        assertEquals(
            TaskOutcome.FAILED,
            result.task(":generateGreeting").getOutcome()
        );
        assertTrue(
            result.getOutput().contains(
                "recipient must not be blank"
            )
        );
    }
}
~~~

### 11.2. What do these tests verify?

- **Default case:** extension exists, defaults are applied, task runs and writes file.
- **Configuration case:** consumer overrides `salutation` and `recipient`, Provider wiring preserves values.
- **Incremental case:** second run with identical source/outputs receives `UP_TO_DATE` because `@Input`/`@OutputFile` are declared.
- **Failure case:** invalid business input fails the task, `GradleRunner.buildAndFail()` does not mask errors, assertion checks message.
- **Plugin classpath:** uses the real plugin ID in the `plugins` DSL, supported by `withPluginClasspath()`.

In the tests above, `--no-build-cache` ensures the first run does not hit `FROM_CACHE` from a previous cache; `--no-configuration-cache` isolates the basic TestKit test from separate serialization testing. **A test must not assert `SUCCESS` on every first run if a shared Build Cache is enabled and a matching entry already exists.**

### 11.3. `build()` vs `buildAndFail()`

- `GradleRunner.build()` expects the build to succeed; if it fails, the test throws an exception.
- `GradleRunner.buildAndFail()` expects the build to fail; if it succeeds, the test throws an exception.
- `BuildResult.getOutput()` is the Gradle process output, not just the report file output.
- `BuildResult.task(":generateGreeting").getOutcome()` reads the task outcome; if the task is absent, `task(...)` can return null — a sign of an invalid fixture or plugin declaration.
- `withPluginClasspath()` uses metadata generated by `java-gradle-plugin`; if the metadata file is missing, a classpath metadata error occurs rather than “plugin not found” inside the fixture.
- JUnit Jupiter's `@TempDir` creates a separate project dir per test invocation, preventing tests from clobbering each other's outputs.

**Do not** let a TestKit fixture run Maven publish/upload secrets or read production environments. Functional tests run real build logic and therefore have the permissions of the user/runner, not a security sandbox against malicious code.

## 12. Running Plugin Tests and Checking Validation

From `internal-plugin-lab/plugin/`:

~~~bash
# Check version and tasks created by the Plugin Development plugin.
./gradlew --version
./gradlew tasks --all

# Compile plugin, unit tests, and TestKit functional tests.
./gradlew clean test --stacktrace --console=plain

# Gradle static validation for custom task types/properties.
./gradlew validatePlugins --stacktrace --console=plain

# Verification + plugin descriptor/JAR.
./gradlew check jar --console=plain
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat --version
.\gradlew.bat clean test --stacktrace --console=plain
.\gradlew.bat validatePlugins --stacktrace --console=plain
.\gradlew.bat check jar --console=plain
~~~

**Expected test count for the lab code:** `GreetingTextTest` has 3 JUnit cases; `HelloReportPluginFunctionalTest` has 4 JUnit cases, totaling **7 tests** when classes/methods are discovered by JUnit Platform as declared. Several other Gradle tasks (compile, `pluginDescriptors`, `pluginUnderTestMetadata`) run before `test`; do not equate the total build task log with the number of JUnit tests.

To inspect outputs:
- Plugin test XML: `plugin/build/test-results/test/`.
- HTML: `plugin/build/reports/tests/test/index.html`.
- Plugin implementation JAR: `plugin/build/libs/internal-greeting-plugin-1.0.0.jar`.
- Plugin descriptor: entry `META-INF/gradle-plugins/dev.example.hello-report.properties` inside the JAR.
- Task validation: `validatePlugins` reports annotation issues if task types violate API constraints; do not suppress validation warnings as a long-term fix.

### Checking the JAR descriptor

~~~bash
jar tf build/libs/internal-greeting-plugin-1.0.0.jar
~~~

Look for entries in the list:

~~~text
META-INF/gradle-plugins/dev.example.hello-report.properties
dev/example/gradle/HelloReportPlugin.class
dev/example/gradle/GenerateGreetingTask.class
dev/example/gradle/GreetingExtension.class
dev/example/gradle/GreetingText.class
~~~

Normally the JAR also contains `META-INF/MANIFEST.MF` and package directory entries; they are omitted from this partial list. To inspect descriptor contents, use `unzip -p ...` on Unix or an equivalent extraction tool to verify `implementation-class=dev.example.gradle.HelloReportPlugin`.

## 13. Build Cache and Configuration Cache: Extending Tests

The plugin will run across multiple workspaces/CI runners. Beyond “it runs”, verify **correctness when Gradle reuses outputs or configuration**.

### 13.1. Build Cache: same input → same bytes

In the basic TestKit lab, Build Cache was disabled. In the consumer you can experiment with:

~~~bash
# Consumer has applied the plugin and base, using the plugin build's wrapper.
../plugin/gradlew --build-cache generateGreeting
../plugin/gradlew --build-cache generateGreeting

# Task base:clean deletes consumer build/ outputs, not the Gradle cache.
../plugin/gradlew --build-cache clean generateGreeting
~~~

Typical expectations:
- First run executes the action and may store a Build Cache entry.
- Second run is `UP-TO-DATE` because outputs still exist.
- Third run, after `clean` when a matching entry exists, is `FROM-CACHE`.

**Do not guarantee `FROM-CACHE` if caching is disabled, keys change, the task is not stored, or the repository cache has issues.** Use `--info`/`-Dorg.gradle.caching.debug=true` to analyze cache keys. For a no-cache control comparison: `--no-build-cache --rerun-tasks`.

**If the task adds an input file:** annotate `@InputFile`/`@InputFiles`, choose `@PathSensitive(PathSensitivity.RELATIVE)` when semantics depend on relative paths, or `@Classpath` when the input is a classpath. Do not use `@Internal` to hide a real input. Only apply `@CacheableTask` when the task is deterministic/relocatable and has no side effects outside tracked outputs.

### 13.2. Configuration Cache: distinct from Build Cache

Configuration Cache stores the task graph/configuration state; it **does not** replace the task output cache. In this plugin:
- `apply` works at configuration time, registering Providers/tasks.
- `@TaskAction` only reads task input/output properties, never calling `Project`.
- Extension→task wiring is Provider-based, avoiding eager `project.afterEvaluate` or `get()`.
- No mutable `Project`/Gradle model state is held in static globals.

In the consumer:

~~~bash
../plugin/gradlew --configuration-cache generateGreeting
../plugin/gradlew --configuration-cache generateGreeting
~~~

The second run normally prints `Reusing configuration cache.` if build/settings/plugin configuration inputs have not changed. At the same time, the task may be `UP-TO-DATE` — those are **two independent optimizations**.

To add a TestKit CC functional test, create a runner helper without `--no-configuration-cache`, run twice with `--configuration-cache`, and assert the output contains `Reusing configuration cache.`. If the test fails, inspect the HTML report generated by Gradle and check whether the task action accesses `Project`/`Configuration` or a closure captures unserializable state.

### 13.3. TestKit across other Gradle versions

`GradleRunner.withGradleVersion("...")` lets you test the plugin against specific Gradle versions when you need a compatibility matrix. Java snippet example:

~~~java
GradleRunner.create()
    .withProjectDir(projectDir.toFile())
    .withGradleVersion("9.9.0")
    .withArguments("generateGreeting", "--stacktrace")
    .withPluginClasspath()
    .build();
~~~

This is a **code fragment**, assuming `projectDir` and the fixture were created as in section 11. TestKit may download the Gradle distribution and require network access. Do not blindly run a version matrix against Gradle releases that do not support the plugin's Java runtime/toolchains. A Gradle plugin compiled with Java 17 classes requires a Gradle runtime supporting Java 17 when loading the implementation.

### 13.4. TestKit and isolated Gradle User Home

Functional tests run child Gradle builds, which can affect the machine's Gradle User Home/caches/daemons. If CI runs tests in parallel or uses shared runners, consider specifying a dedicated TestKit directory/Gradle User Home, limiting concurrency, and ensuring fixtures do not share output paths. Do not make `GradleRunner.withDebug(true)` the default; debug mode runs the Gradle build inside the same JVM, creating side effects/compatibility behavior different from real builds. Avoid passing production secrets into the TestKit runner environment.

## 14. Publishing to a Local Maven Repository and Testing with a Real Consumer

TestKit does not require publishing the plugin, but publishing to a **file-based Maven repository** is a distinct test: it verifies that plugin markers and metadata are generated properly so **an independent Gradle build** can resolve the ID/version.

From `internal-plugin-lab/plugin/`:

~~~bash
./gradlew clean check validatePlugins \
  publishAllPublicationsToLocalStagingRepository \
  --stacktrace --console=plain
~~~

PowerShell:

~~~powershell
.\gradlew.bat clean check validatePlugins publishAllPublicationsToLocalStagingRepository --stacktrace --console=plain
~~~

Plugin Development + Maven Publish creates:
- Main `pluginMaven` publication containing the implementation JAR and metadata.
- `helloReportPluginMarkerMaven` publication for ID `dev.example.hello-report`.
- Marker dependency pointing to the main plugin artifact.
- File-based repository under `plugin/build/local-repo/`.
- No credentials or production network uploads; writes solely to the plugin project's build directory.

### Expected Maven coordinates

~~~text
dev.example.build:internal-greeting-plugin:1.0.0
dev.example.hello-report:dev.example.hello-report.gradle.plugin:1.0.0
~~~

**The two coordinates are distinct and both matter.** If only the main JAR exists while the marker POM is missing, consumer `plugins { id("dev.example.hello-report") version "1.0.0" }` can fail plugin resolution.

### 14.1. Consumer `consumer/settings.gradle.kts`

~~~kotlin
pluginManagement {
    repositories {
        // A file-based repository produced by the sibling plugin build.
        maven {
            url = uri("../plugin/build/local-repo")
        }

        // Fallback for other external plugins, not required for lab ID.
        gradlePluginPortal()
    }
}

rootProject.name = "hello-consumer"
~~~

**`pluginManagement` must be in Settings**, not `repositories { mavenCentral() }` in the consumer build script. The repository used to resolve **plugin markers** is separate from the repository used to resolve application dependencies. If the file repository has not been published yet, the consumer cannot resolve the ID/version from it.

### 14.2. Consumer `consumer/build.gradle.kts`

~~~kotlin
plugins {
    base
    id("dev.example.hello-report") version "1.0.0"
}

greeting {
    salutation.set("Xin chào")
    recipient.set("Ada")
}
~~~

`base` provides the `clean` lifecycle task to practice cache restoration. The plugin implementation itself does not apply `base` or `java` because the task does not need them.

### 14.3. Using the plugin build's Wrapper to run the consumer

From `internal-plugin-lab/consumer/`, Unix/macOS:

~~~bash
../plugin/gradlew -p . generateGreeting --console=plain

# Read the file generated by the task.
cat build/generated/greeting.txt

# Inspect task registration and documentation group membership.
../plugin/gradlew -p . tasks --all
~~~

Windows PowerShell:

~~~powershell
..\plugin\gradlew.bat -p . generateGreeting --console=plain
Get-Content build/generated/greeting.txt
..\plugin\gradlew.bat -p . tasks --all
~~~

Expected file contents:

~~~text
Xin chào, Ada!
~~~

The Gradle task console may end with `BUILD SUCCESSFUL` afterward; do not claim `cat` prints Gradle output. If the plugin project and consumer live in separate repositories on different machines, each project should have **its own Wrapper**; reusing the sibling wrapper here is only so the lab does not need to generate a second Wrapper.

### 14.4. Changing configuration and proving task invalidation

Change `recipient.set("Ada")` to `recipient.set("Linh")` in the consumer build:

~~~kotlin
greeting {
    salutation.set("Xin chào")
    recipient.set("Linh")
}
~~~

Re-run `generateGreeting`. The file content must be:

~~~text
Xin chào, Linh!
~~~

Because `recipient` is an `@Input` of the task, Gradle must produce the output matching the new input — either executing the action or restoring a cache entry stored for the new input, **never** retaining the stale `Ada` report.

## 15. Another Option: Using an Included Build Instead of Maven Staging

If a plugin serves only a single monorepo, you can use a composite build instead of publishing to a repository first.

Example structure:

~~~text
monorepo/
├── settings.gradle.kts
├── build.gradle.kts
└── build-logic/
    ├── settings.gradle.kts
    ├── build.gradle.kts
    └── src/main/java/... (plugin classes)
~~~

`monorepo/settings.gradle.kts` includes:

~~~kotlin
pluginManagement {
    includeBuild("build-logic")

    repositories {
        gradlePluginPortal()
    }
}

rootProject.name = "monorepo"
~~~

`monorepo/build-logic/build.gradle.kts` can use `java-gradle-plugin` and `gradlePlugin.plugins` similarly to the plugin lab (adjusting project name/group/version as desired). Root/subproject `build.gradle.kts` applies the plugin:

~~~kotlin
plugins {
    id("dev.example.hello-report")
}
~~~

In a composite/included plugin build, Gradle resolves the plugin implementation directly from the included build and usually **does not need a version** for this local plugin. There is no need to publish markers to a Maven repo to test within the monorepo.

**Do not confuse `includeBuild("build-logic")` with `include("build-logic")`**. An included build is a separate Gradle build, whereas `include` creates a subproject sharing the same Settings. `pluginManagement.includeBuild` must be placed early when resolving plugins via the `plugins` DSL.

When an organization has many independent repositories, publishing a binary plugin to a private Maven repository is usually preferable because it provides version pinning and rollback support.

## 16. Extension and Task API Design Guidelines as the Plugin Grows

The lab has two string properties, but real internal plugins may need:

| Need | Gradle Provider type | Appropriate task annotation |
| --- | --- | --- |
| Strings, booleans, numbers | `Property<T>` | `@Input`. |
| Lists/maps of values | `ListProperty<T>`/`MapProperty<K,V>` | `@Input` if values are serializable. |
| Input file | `RegularFileProperty` | `@InputFile` and `@PathSensitive`. |
| Input directory | `DirectoryProperty`/`ConfigurableFileCollection` | `@InputDirectory`/`@InputFiles`. |
| Output file | `RegularFileProperty` | `@OutputFile`. |
| Output directory | `DirectoryProperty` | `@OutputDirectory`. |
| Compile/runtime classpath | `ConfigurableFileCollection` | `@Classpath`, or `@CompileClasspath` per semantics. |
| Nested structured config | Managed type + `@Nested` getters | Gradle fingerprints nested annotated properties. |
| Secret not affecting output | Provider/env/service injection with proper policy | Never put secrets in artifacts/cache; consider not caching tasks with external side effects. |
| Untracked execution metadata | Specialized APIs when truly untrackable | Do not blindly attach `@CacheableTask`. |

### When adding an input file

Illustrative code **snippet inside a task type**:

~~~java
@InputFile
@PathSensitive(PathSensitivity.RELATIVE)
public abstract RegularFileProperty getTemplateFile();
~~~

Requires imports `org.gradle.api.tasks.InputFile`, `PathSensitive`, `PathSensitivity`, and `org.gradle.api.file.RegularFileProperty`. The task action must actually read the template file and use it in the output, and the plugin/consumer app must provide a default or required value. **This is not a complete Java file**, just an additional getter on an existing task.

`PathSensitivity.RELATIVE` prevents embedding the absolute checkout path into the cache key when the relative file name/path is meaningful. Do not switch to `PathSensitivity.NONE` carelessly if the generator depends on path/name. For classpath inputs, use `@Classpath` instead of fingerprinting every absolute JAR path like a plain file.

### Conventions for output directories

If a task generates multiple files, use `@OutputDirectory DirectoryProperty` instead of a single `@OutputFile`; ensure only one task owns a given directory so two tasks do not overwrite `build/generated/` simultaneously.

### Separating plugin capabilities and defaults

- A plugin can register tasks/types without applying the Java plugin when unnecessary.
- If a task only makes sense when the `java` plugin is present, use `project.getPluginManager().withPlugin("java", applied -> { ... })` to react upon plugin application.
- Avoid `afterEvaluate`, global mutable statics, eager `tasks.all { ... }`, and unnecessary `task.get()`; they slow configuration and break Configuration Cache compatibility.
- To apply default conventions across modules, keep configuration overridable and document property names.
- Never call `System.getenv(...)` directly inside `@TaskAction` bypassing `@Input` tracking; wire an environment-variable Provider into a task property during configuration.

## 17. Common TestKit Errors and How to Fix Them

| Error/symptom | Common cause | Troubleshooting steps |
| --- | --- | --- |
| `Plugin [id: 'dev.example.hello-report'] was not found` in TestKit | Wrong plugin ID, missing metadata injection, fixture using another `apply` form. | Check `gradlePlugin.plugins.id`, `implementationClass`, `withPluginClasspath()`, and `pluginUnderTestMetadata`. |
| `InvalidPluginMetadataException` | `plugin-under-test-metadata.properties` missing from test runtime classpath. | Use `java-gradle-plugin`, proper test source set/task, do not delete metadata task. |
| `NoClassDefFoundError` on apply | Missing dependency / incompatible Gradle API version. | `dependencies`, main/test runtime classpath, Gradle version matrix. |
| `Cannot create instance of abstract type` | Managed extension/task lacks proper property getter or wrong constructor service injection. | Check Gradle managed types docs; use abstract getters and `ObjectFactory` properly. |
| `validatePlugins` warns of missing annotation | Getter not marked input/output/internal or wrong annotation used. | Annotate `@Input`/`@OutputFile`/`@Nested` properly, do not blanket `@Internal`. |
| First test `TaskOutcome.SUCCESS` unstable | Shared cache already warm or dirty output fixture. | Fresh `@TempDir`, `--no-build-cache`; avoid asserting exact logs. |
| `secondRunIsUpToDate` reports `SUCCESS` | Input/output/task implementation changed between runs or output deleted/modified. | Keep fixture/runner args stable, debug with `--info`. |
| Test reports `FROM_CACHE` when expecting `SUCCESS` | Build Cache enabled with an existing cache entry. | Disable Build Cache for deterministic outcome tests. |
| Extension override does not change report | Plugin called `extension.getX().get()` early or task didn't map Provider. | Use `task.getX().set(extension.getX())`. |
| Task runs during configuration | File I/O placed in `Plugin.apply`/task registration block. | Move I/O into `@TaskAction`. |
| Task is not cacheable | Missing `@CacheableTask` or input/output validation failure. | `validatePlugins`, `--info`, inspect output ownership. |
| Configuration Cache fails | Task action accesses `Project`, captures state, or uses unsupported APIs. | Read configuration cache report, use task properties/Providers. |
| Unit tests pass but consumer fails | Missing plugin marker, wrong repository, or version not published. | Test local Maven publishing and independent consumer Plugin DSL. |
| `generateGreeting` task does not appear | Plugin not applied to target project or wrong ID. | `./gradlew :module:tasks --all`, check `plugins` block. |
| `greeting { }` unresolved reference in Kotlin DSL | Applied with legacy `apply(plugin = ...)` skipping generated accessors, or plugin unresolved. | Use Plugin DSL `plugins { id(...) }`; if legacy apply, use `extensions.configure<GreetingExtension>` with imports/classpath. |
| `publish...ToLocalStagingRepository` missing | Missing `maven-publish` or different repository/publication names. | `./gradlew tasks --all`, check `gradlePlugin` and Maven Publish. |
| Plugin marker exists but implementation JAR missing | Main publication broken/not created. | Check `pluginMaven`, `publishAllPublications...`, Maven dependency in marker POM. |
| Consumer resolves but task file is wrong | Different input defaults, encoding, or custom report path. | Inspect actual file, TestKit behavior assertions, Gradle task inputs. |
| Local tests run but CI fails | JDK/Gradle/OS dependency, network, Gradle User Home. | Pin Wrapper/JDK, test compatibility, avoid machine-specific paths. |

**Systematic debugging commands:**

~~~bash
./gradlew test --stacktrace --info
./gradlew validatePlugins --stacktrace
./gradlew pluginDescriptors pluginUnderTestMetadata
./gradlew tasks --all
./gradlew dependencies --configuration testRuntimeClasspath
~~~

These commands run inside the **plugin project**. `pluginDescriptors`/`pluginUnderTestMetadata` only generate metadata; they do not replace TestKit functional tests.

## 18. TestKit, Plugin Publishing, and Release Pipeline

An internal plugin becomes a **build-time dependency executing code** inside consumer builds. Releasing a plugin can impact the entire organization's CI/CD, so controls are essential:

1. Plugin ID uses an organization-owned reverse-domain namespace; avoid collisions with core/external plugins.
2. Fixed version with a SemVer/compatibility policy; never overwrite the same version with different JAR bytes.
3. Run unit tests, TestKit functional tests, `validatePlugins`, and a local Maven consumer.
4. Check the Gradle compatibility matrix / Java runtime compatibility.
5. Pin the Gradle Wrapper/JDK and versions of JUnit/third-party plugin dependencies.
6. Run tests with `--configuration-cache` if compatibility is advertised.
7. Run cache correctness tests for tasks annotated with `@CacheableTask`.
8. Publish only from protected tag/branch CI jobs; never give release credentials to PRs.
9. Configure repository authentication via typed credentials/Gradle Providers or short-lived tokens; never commit passwords.
10. Separate local staging and production Maven repositories; check plugin marker and main artifacts.
11. Consumer projects should pin plugin versions; test upgrades on a canary before wide rollout.
12. Maintain changelogs, deprecation policies, compatibility notes, and rollback commands.
13. Monitor plugin resolution errors and Gradle deprecations post-release.
14. Use dependency verification and treat Gradle build logic/plugin JARs as part of the software supply chain.

### Sample CI: verification only on PRs

~~~yaml
name: Internal Gradle plugin CI

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  verify-plugin:
    runs-on: ubuntu-latest
    defaults:
      run:
        working-directory: plugin
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "17"

      - uses: gradle/actions/setup-gradle@v6

      - name: Validate and run TestKit tests
        run: ./gradlew clean check validatePlugins --stacktrace

      - name: Publish candidate to local file repository
        run: ./gradlew publishAllPublicationsToLocalStagingRepository

      - name: Archive reports on failure
        if: failure()
        uses: actions/upload-artifact@v4
        with:
          name: plugin-test-reports
          path: plugin/build/reports/tests/**
          if-no-files-found: ignore
~~~

**Explanation:** this workflow only runs verification and local staging; it **does not publish to production** and has no Maven tokens. Production release should be a separate workflow/job running only on protected tags with approvals, repository URL/credential policies, checksums/provenance, and immutable version enforcement. Release runners should not share Gradle User Home/caches with untrusted PRs.

With Maven-published plugins, `publishAllPublicationsToLocalStagingRepository` targets the right local repository; once a remote repository is added, avoid invoking aggregate `publish` in PRs since it may touch multiple endpoints.

## 19. Comparing Good API Design vs Anti-Patterns

| Decision point | Recommended approach | Anti-pattern |
| --- | --- | --- |
| Task registration | `tasks.register(...)`. | `tasks.create(...)` eager creation. |
| Defaults | `Property.convention(...)`. | Early `Property.set(...)` making overrides difficult. |
| Extension→task mapping | `task.getX().set(extension.getX())`. | `task.getX().set(extension.getX().get())` at configuration time. |
| File output | `layout.buildDirectory.file(...)`. | Hard-coded absolute `/tmp/...` or source tree paths. |
| Work timing | `@TaskAction`. | `Files.writeString` inside `apply`. |
| Input declaration | Complete `@Input`/`@InputFile`/... | Hidden reads from env/network/clock. |
| Caching | `@CacheableTask` when deterministic. | Caching deploy/email/publish tasks with side effects. |
| Logic testing | JUnit unit tests. | Only `println` and reading logs manually. |
| Plugin contract testing | TestKit `GradleRunner`. | Instantiating Plugin class with `new` and assuming Gradle DSL works. |
| Plugin resolution testing | Publish marker+main and independent consumer. | Running only TestKit injected plugin classpath. |
| CC testing | Two invocations with identical task graph and `--configuration-cache`. | One store run and assuming reuse passes. |
| Plugin release | Protected job + version pinning. | Untrusted PR pushing to shared plugin repository. |

### Three irreplaceable test levels

**Unit tests:** `GreetingTextTest` prove string formatting and validation.

**Functional TestKit:** `HelloReportPluginFunctionalTest` prove Gradle resolves the plugin ID, extension, task action, and outputs/outcomes.

**Published-consumer tests:** `consumer` proves the main JAR + marker POM and repository resolve via Plugin DSL just as another real repository consumes it.

A production system should have all three, plus a compatibility matrix across supported Gradle/JDK versions.

## 20. Pre-Release Plugin Self-Check Checklist

- [ ] Plugin ID belongs to an internal namespace with no collisions.
- [ ] `implementationClass` matches package/class and the JAR descriptor exists.
- [ ] Extension has managed properties with sensible defaults.
- [ ] Consumers can override properties without accessing internals.
- [ ] Plugin `apply` only configures/registers, performing no I/O.
- [ ] Tasks are registered lazily with `TaskProvider`.
- [ ] Task inputs/outputs are fully annotated.
- [ ] `@CacheableTask` is used only when the task is deterministic/relocatable.
- [ ] Output path is under the build directory and does not overlap with other tasks.
- [ ] Unit tests cover pure logic.
- [ ] Temporary TestKit fixture contains `settings.gradle.kts`/`build.gradle.kts`.
- [ ] TestKit uses `withPluginClasspath()` following conventions.
- [ ] Functional tests check defaults, overrides, up-to-date, and invalid inputs.
- [ ] `validatePlugins` reports no property annotation issues.
- [ ] TestKit classpath metadata is generated automatically.
- [ ] Configuration Cache store/reuse tested if compatibility is advertised.
- [ ] Build Cache restore tested after clean with matching output bytes.
- [ ] Main Maven plugin artifact published to local staging.
- [ ] Plugin marker publication published alongside main.
- [ ] Independent consumer resolves and applies ID/version.
- [ ] `Gradle Wrapper` and JDK 17 are pinned/validated.
- [ ] Plugin source and transitive dependencies reviewed for security.
- [ ] PR CI has no production publishing credentials.
- [ ] SemVer/deprecation/rollback policy is clear.
- [ ] `mavenLocal()` is not relied upon as sole proof for remote consumers.
- [ ] Release artifacts are immutable and have provenance/signatures if required by policy.

## 21. Extended Exercises and Self-Check Questions

**Exercise A — Add an output file parameter:** add `RegularFileProperty getOutputFile()` to the extension, default it from `layout.buildDirectory.file(...)`, and map it to the task output property. Test with TestKit when the consumer changes the output path. Do not hardcode absolute paths.

**Exercise B — Add a template input file:** add `RegularFileProperty getTemplateFile()` to the task with `@InputFile`/`@PathSensitive(RELATIVE)`, declare the input source on the extension/consumer, and assert output contents change when the template changes. Test relocating the checkout path while preserving the relative path.

**Exercise C — Config Cache:** add a TestKit test invoking `--configuration-cache` twice and checking for `Reusing configuration cache.`. Intentionally introduce and then fix a `getProject()` call from the task action to inspect the report.

**Exercise D — Plugin version 1.1:** add an optional property with a safe default, preserving compatible DSL. Stage v1.1.0 locally and test a canary consumer pinning the new version; inspect JAR/marker without overwriting 1.0.0.

Self-check questions:

1. When should you use a binary plugin instead of a task in `build.gradle.kts`?
2. Do `Plugin<Project>` and `Plugin<Settings>` share the same target?
3. What is the difference between plugin ID, declaration name, task name, and Maven coordinates?
4. What does `java-gradle-plugin` do automatically for API, descriptors, and TestKit?
5. Why is `maven-publish` required alongside it to produce plugin marker publications?
6. How is `GreetingExtension` a managed abstract type?
7. How does `Property.convention(...)` differ from `Property.set(...)`?
8. Why shouldn't `extension.getRecipient().get()` be called eagerly inside `apply`?
9. How does `tasks.register(...)` differ from `tasks.create(...)`?
10. Why is `@Input` placed on the task rather than only on the extension?
11. Which optimizations does `@OutputFile` enable Gradle to perform?
12. Does `@CacheableTask` guarantee every task becomes `FROM-CACHE`?
13. Why shouldn't a task with network side effects be output-cached arbitrarily?
14. Does `UP-TO-DATE` mean the same thing as `FROM-CACHE`?
15. Where does `GradleRunner.withPluginClasspath()` get its metadata?
16. Why does the TestKit fixture use `plugins { id(...) }` in this lesson?
17. When is `GradleRunner.buildAndFail()` used?
18. How do `TaskOutcome.SUCCESS` and `UP_TO_DATE` differ on the second run?
19. Can TestKit verify publication markers from a Maven repository on its own?
20. Why is an independent consumer test needed?
21. How does `pluginManagement.repositories` differ from an application project's `repositories`?
22. What coordinate structure does a plugin marker POM use?
23. How does Gradle Configuration Cache differ from task output Build Cache?
24. For a Java class using Gradle APIs, why can't you just run `javac` without a classpath?
25. Which kind of input suits `@PathSensitive(RELATIVE)`?
26. Why are overlapping output directories a caching risk?
27. If `validatePlugins` reports missing annotations, should you put `@Internal` on everything?
28. When bumping a plugin version, where should Gradle/JDK compatibility and consumers be checked?
29. If a plugin version is used by dozens of CI pipelines, why must release credentials be protected?
30. What distinct roles do the three test levels (unit, TestKit, and published-consumer) serve?

## 22. Official Documentation

- [Gradle — Binary Plugins](https://docs.gradle.org/current/userguide/implementing_gradle_plugins_binary.html): `Plugin<Project>`, extensions, custom tasks, lazy mapping, and conventions.
- [Gradle — Implementation Options for Plugins](https://docs.gradle.org/current/userguide/implementing_gradle_plugins.html): script/buildSrc/included build/binary plugins.
- [Gradle — Java Gradle Plugin Development Plugin](https://docs.gradle.org/current/userguide/java_gradle_plugin.html): `java-gradle-plugin`, `pluginDescriptors`, `pluginUnderTestMetadata`, `validatePlugins`, main/marker Maven publications.
- [Gradle — Testing Build Logic with TestKit](https://docs.gradle.org/current/userguide/test_kit.html): `GradleRunner`, `withPluginClasspath()`, build fixtures, Gradle version matrix.
- [Gradle — Testing Plugins](https://docs.gradle.org/current/userguide/testing_gradle_plugins.html): unit vs functional tests, source set layouts, and TestKit.
- [Gradle — Best Practices for Testing](https://docs.gradle.org/current/userguide/best_practices_testing.html): custom plugin functional tests.
- [Gradle — Preparing to Publish Plugins](https://docs.gradle.org/current/userguide/preparing_to_publish.html): local staging Maven repository and independent consumer.
- [Gradle — Maven Publish](https://docs.gradle.org/current/userguide/publishing_maven.html): publication tasks and repository models.
- [Gradle — Build Cache](https://docs.gradle.org/current/userguide/build_cache.html): `@CacheableTask`, output caching, correctness.
- [Gradle — Incremental Build](https://docs.gradle.org/current/userguide/incremental_build.html): annotated task inputs/outputs and up-to-date checks.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): configuration reuse and task action restrictions.
- [Gradle — Creating and Registering Tasks](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html): lazy task registration/Provider graph.
- [Gradle — Lazy Configuration](https://docs.gradle.org/current/userguide/lazy_configuration.html): `Property`, `Provider`, conventions, and lazy task values.
- [Gradle — Composite Builds](https://docs.gradle.org/current/userguide/composite_builds.html): `includeBuild` for local plugin resolution.
- [Gradle — Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html): controlled Gradle version and distribution verification.