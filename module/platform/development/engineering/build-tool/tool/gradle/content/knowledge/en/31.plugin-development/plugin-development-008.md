# Actionable Configuration Error Messages and Forward-Compatible APIs in Gradle Plugin Development

## 1. Two vital responsibilities of a Gradle plugin author

A good Gradle plugin does more than succeed in the author's environment. It must tell users **where the mistake is, why it is wrong, and how to fix it**, while keeping stable the parts of the plugin that other build scripts already depend on.

Two requirements of this lesson:

1. **Actionable configuration error messages:** name the exact plugin/task/property, valid constraint, cause, and fix; never leave users staring at `NullPointerException` or `IllegalStateException: bad value`.
2. **Forward-compatible APIs:** changes to plugin IDs, extension DSL, task names, public classes, properties, defaults, outputs, Gradle/JDK requirements, and migration policies must be carefully controlled.

Example of a context-poor error:

~~~text
> Failed to apply plugin
> IllegalStateException: bad configuration
~~~

Example of a helpful error:

~~~text
GRT-001 Invalid greeting configuration for :app:verifyGreeting:
greeting.message must contain non-whitespace text.
Set greeting { message.set("Hello") }.
~~~

The lines in the second example can be emitted by plugin code. The surrounding **Gradle error frame**—such as `FAILURE: Build failed...`, task path, suggestions to run `--stacktrace`, and indentation—varies by Gradle version; do not build consumer tests against verbatim full console output.

After this lesson, you will:

- Distinguish **plugin application/configuration** errors from **task input validation/task execution** errors.
- Use `InvalidUserDataException` for invalid user-supplied data, `GradleException` for general build failures, and the **Gradle Problems API** for structured issue reporting.
- Write error messages containing property path, error code, valid bounds, remediation, and documentation.
- Use `Property<T>`, `Provider<T>`, and `convention` to avoid reading configuration prematurely.
- Build a **real Java 17 binary Gradle plugin** via `java-gradle-plugin` with a clean extension and task.
- Run the plugin in an application consumer, trigger both valid and intentional error cases, and write **Gradle TestKit functional tests**.
- Manage the **public API contract**, deprecation, compatibility matrices, semantic versioning, and migrations.
- Avoid Gradle internal APIs, plugin-order traps, Configuration Cache issues, and hard-to-debug pitfalls.

Sections provide complete filenames, project structure, Java code, and `javac`/`java` commands where appropriate. Standalone code fragments are explicitly labeled as **additive snippets**, not standalone programs.

## 2. What do users actually treat as a plugin's API?

A consumer typically writes:

~~~kotlin
plugins {
    id("dev.example.greeting")
}

greeting {
    message.set("Hello")
    maxLength.set(40)
}

tasks.named("check") {
    dependsOn("verifyGreeting")
}
~~~

All of the following become part of the contract:

| Component | Example | Impact if changed |
| --- | --- | --- |
| Plugin ID | `dev.example.greeting` | Consumers fail to resolve the plugin if the old ID is removed. |
| Extension name | `greeting` | Existing Kotlin/Groovy DSL blocks fail to exist. |
| Property name | `message`, `maxLength` | Existing getters/accessors/configs may break. |
| Property type | `Property<String>` | Changing to `String`/another enum can break source/binary compatibility. |
| Default | `message.convention("Hello")` | Output changes even when consumer made no script edits. |
| Validation rule | `maxLength` 1..120 | Tightening bounds can fail previously valid builds. |
| Task name | `verifyGreeting` | CI commands like `:app:verifyGreeting` break. |
| Task inputs/outputs | `@Input` and report output paths | Up-to-date/cache and scripts consuming artifacts are affected. |
| Error code | `GRT-001` | Support and tests may depend on error IDs. |
| Public class | `GreetingExtension` | Java/Kotlin clients may import it directly. |
| Supported Gradle/JDK | E.g., Gradle releases supporting Java 17 | Raising min version impacts CI and Wrappers. |
| Behavior | Task graph, plugin apply order | Builds may produce different results even though scripts still compile. |

**An API is not only Java methods.** DSLs, plugin IDs, defaults, output files, plugin application behavior, and even error-code contracts all require backward-compatibility consideration.

### Levels of compatibility

- **Source compatibility:** old build scripts/client code still compile when upgrading the plugin.
- **Binary compatibility:** previously compiled classes/clients can still invoke required signatures.
- **Behavioral compatibility:** outputs/artifacts/task graphs/defaults do not change unannounced.
- **Tooling compatibility:** the plugin works in Gradle CLI, IDE Tooling API, TestKit, Configuration Cache, and committed Gradle versions.

A plugin can keep every method signature intact yet change a default output path; consumers still compile, yet release pipelines break. That is a **breaking behavioral change**.

## 3. When do errors occur: application, configuration, or execution?

Gradle has initialization, configuration, and task execution. Plugins normally apply during configuration.

~~~text
settings.gradle.kts
       |
       v
plugins { id("dev.example.greeting") }
       |
       v
GreetingPlugin.apply(Project)
       |
       +--> create greeting extension
       +--> set conventions
       +--> register VerifyGreetingTask (lazy)
       |
       v
consumer greeting { message.set("...") }
       |
       v
Gradle determines task graph
       |
       v
task inputs are resolved/validated
       |
       v
VerifyGreetingTask.@TaskAction
       |
       +--> valid -> success
       +--> invalid -> InvalidUserDataException
~~~

Because consumers configure `greeting` **after** Gradle applies the plugin, do not read properties prematurely and emit false errors.

### Three common error categories

| Error | When is enough data available to report? | Where to handle |
| --- | --- | --- |
| Plugin applied to root when contract allows subprojects only | Immediately inside `Plugin.apply`. | Fail fast with a message stating valid targets. |
| `greeting.message` contains only whitespace | After configuration finishes and the property resolves. | Task validation/`@TaskAction`. |
| Plugin cannot access output file | When task executes/writes file. | Fail with output path and cause, avoiding secret leaks. |

**Never call `extension.getMessage().get()` inside `Plugin.apply`** just to validate a value that the consumer can still `set(...)` on later lines. When a mandatory plugin-wide policy is needed, consider a validation task wired into the appropriate lifecycle or a public domain-specific API with clear rules.

### `afterEvaluate` is not the default solution

`project.afterEvaluate { ... }` can read values once project configuration finishes, yet often introduces order coupling and hinders lazy configuration, Isolated Projects, and the Configuration Cache. When only validating properties used by a task, choose `Property/Provider` and task validation. If failing at configuration time is strictly unavoidable, model the exact moment final data exists rather than tossing in a hook to dodge early `get()` errors.

### Gradle task input validation vs. domain validation

A task has:

~~~java
@Input
public abstract Property<String> getMessage();
~~~

If the property **has no value**, Gradle fails input validation **before `@TaskAction`**. If it holds a whitespace string, `@Input` does not understand the business rule "non-blank"; the custom task action must check it. Therefore do not promise every error will carry the exact same error code when configuration is completely missing.

## 4. What fields should an error message include?

Template:

~~~text
<STABLE_ERROR_CODE> <WHAT failed> at <project/task>
Property: <extension.property>
Reason: <specific constraint violated>
Expected: <allowed values or type>
Fix: <copyable Gradle DSL example>
Docs: <stable documentation URL, if available>
~~~

Example:

~~~text
GRT-002 Invalid greeting configuration for :app:verifyGreeting.
Property: greeting.maxLength
Received: 0
Expected: integer from 1 through 120
Fix in app/build.gradle.kts: greeting { maxLength.set(40) }.
~~~

Key points:
1. Include the **task path** when known, because the same plugin may apply across 20 modules.
2. Include the **property path** users see in the DSL, not just an internal field name.
3. Use a **stable error code**, never naming errors from arbitrary data.
4. State **valid values/bounds** and a practical **remediation step**.
5. If an error comes from an external service/tool, include the service name/exit code/endpoint (redacted).
6. Preserve the exception **cause** so `--stacktrace` stays useful.
7. If linking docs, use real, stable migration/troubleshooting URLs.
8. Never dump passwords, tokens, private keys, secret paths, or raw sensitive configurations.

### Kotlin DSL and Groovy DSL examples

Kotlin:

~~~kotlin
greeting {
    message.set("Hello")
    maxLength.set(40)
}
~~~

Groovy:

~~~groovy
greeting {
    message.set('Hello')
    maxLength.set(40)
}
~~~

A consumer's script language does not have to match the plugin's implementation language. Error messages can show one clear DSL snippet and link to docs covering both.

## 5. Choosing InvalidUserDataException vs. GradleException

Two public Gradle exception classes:
- `org.gradle.api.InvalidUserDataException`, a subclass of `GradleException`, suits **invalid user-supplied data**.
- `org.gradle.api.GradleException` suits **general build/plugin failures** and offers a constructor taking a cause.

Example:

~~~java
throw new InvalidUserDataException(
    "GRT-002: greeting.maxLength must be 1..120. "
    + "Configure greeting { maxLength.set(40) }."
);
~~~

Example handling an I/O failure while preserving the real cause:

~~~java
try {
    // Perform required I/O inside task action.
} catch (IOException cause) {
    throw new GradleException(
        "GRT-020 Cannot write greeting report. "
        + "Check the output directory and permissions.",
        cause
    );
}
~~~

These two are **illustrative fragments**, not complete Java files. When catching `IllegalArgumentException` or `IllegalStateException` from internal helpers, not every error needs wrapping, yet user-facing failures must carry context. Never misrepresent an implementation bug as a "you misconfigured the plugin" message.

### Error reporting mechanism selection table

| Purpose | Tool | Outcome |
| --- | --- | --- |
| User entered invalid property | `InvalidUserDataException` | Fails with message. |
| Plugin operational failure preventing task completion | `GradleException` (with cause) | Fails with useful stacktrace. |
| Recoverable warnings and migrations | `ProblemReporter.report` | Structured warning, build continues. |
| Fatal failure needing structured reporting | `ProblemReporter.throwing` | Combines exception with ProblemId/details/solution. |
| Normal operational progress logging | `logger.lifecycle`/`logger.info` | Logs, does not replace issue reporting. |

**Do not report the same warning twice** via both the Problems API and `logger.warn`. Gradle may display it twice under `--warning-mode=all`/IDEs.

## 6. Hands-on lab: real Java 17 Gradle plugin and consumer

The lab creates plugin ID `dev.example.greeting`. The plugin registers extension `greeting` and task `verifyGreeting`; the task reads `Property` values from the extension, checks domain rules, and emits actionable errors.

### 6.1. File tree

~~~text
plugin-error-lab/
├── settings.gradle.kts
├── build.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
├── build-logic/
│   ├── settings.gradle.kts
│   ├── build.gradle.kts
│   └── src/
│       ├── main/java/dev/example/gradle/
│       │   ├── GreetingExtension.java
│       │   ├── VerifyGreetingTask.java
│       │   └── GreetingPlugin.java
│       └── test/java/dev/example/gradle/
│           └── GreetingPluginFunctionalTest.java
└── app/
    ├── build.gradle.kts
    └── src/main/java/demo/app/App.java
~~~

Requirements:
- A generated Gradle Wrapper at root compatible with JDK 17.
- JDK 17 available locally or via Gradle toolchain provisioning.
- Maven Central reachable on first run to fetch JUnit.
- No plugin publishing, Maven Local, or Docker needed; the included build supplies the plugin source.

### 6.2. Root `settings.gradle.kts`

~~~kotlin
pluginManagement {
    includeBuild("build-logic")
}

rootProject.name = "plugin-error-lab"
include("app")
~~~

`includeBuild("build-logic")` adds **an independent build** for the Plugins DSL to resolve IDs. `include("app")` creates a root-build subproject `:app`. Do not replace it with `include("build-logic")` thinking both mechanisms are equivalent.

### 6.3. Root `build.gradle.kts`

~~~kotlin
plugins {
    base
}
~~~

Root does not apply `dev.example.greeting` to all subprojects; `:app` applies it explicitly.

### 6.4. `build-logic/settings.gradle.kts`

~~~kotlin
rootProject.name = "build-logic"
~~~

### 6.5. `build-logic/build.gradle.kts`

~~~kotlin
plugins {
    `java-gradle-plugin`
}

group = "dev.example"
version = "1.0.0"

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

gradlePlugin {
    plugins {
        create("greeting") {
            id = "dev.example.greeting"
            implementationClass = "dev.example.gradle.GreetingPlugin"
            displayName = "Greeting Validation Plugin"
            description = "Demonstrates actionable errors"
        }
    }
}

dependencies {
    testImplementation(gradleTestKit())
    testImplementation(platform("org.junit:junit-bom:5.11.4"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.test {
    useJUnitPlatform()
}
~~~

`java-gradle-plugin` generates plugin descriptors and configures Gradle APIs/TestKit integration. There is no need to manually create `META-INF/gradle-plugins/dev.example.greeting.properties` when using `gradlePlugin.plugins.create(...)` this way. `group/version` coordinates are metadata of the plugin-producing build; consumers in the same composite apply the ID without publishing.

`java.toolchain=17` selects the JDK 17 compiler for plugin sources. **A plugin JAR compiled for Java 17** requires a Gradle runtime JVM capable of loading Java 17 classfiles; never advertise JVM 11 support unless compiled for a compatible target.

### 6.6. Extension `GreetingExtension.java`

~~~java
package dev.example.gradle;

import org.gradle.api.provider.Property;

public abstract class GreetingExtension {
    public abstract Property<String> getMessage();

    public abstract Property<Integer> getMaxLength();
}
~~~

Gradle supports **managed abstract extension types** via `Project.getExtensions().create(...)`. Property getters form the public DSL contract; do not rename them or change return types in a minor release without a migration strategy.

### 6.7. Task `VerifyGreetingTask.java`

~~~java
package dev.example.gradle;

import org.gradle.api.DefaultTask;
import org.gradle.api.InvalidUserDataException;
import org.gradle.api.provider.Property;
import org.gradle.api.tasks.Input;
import org.gradle.api.tasks.TaskAction;

public abstract class VerifyGreetingTask extends DefaultTask {
    @Input
    public abstract Property<String> getMessage();

    @Input
    public abstract Property<Integer> getMaxLength();

    @TaskAction
    public void verify() {
        String message = getMessage().get();
        int maxLength = getMaxLength().get();

        if (maxLength < 1 || maxLength > 120) {
            throw new InvalidUserDataException(
                "GRT-002 Invalid greeting configuration for "
                + getPath()
                + ": greeting.maxLength must be between 1 and 120 "
                + "(received " + maxLength + "). "
                + "Set greeting { maxLength.set(40) }."
            );
        }

        if (message.isBlank()) {
            throw new InvalidUserDataException(
                "GRT-001 Invalid greeting configuration for "
                + getPath()
                + ": greeting.message must contain non-whitespace text. "
                + "Set greeting { message.set(\"Hello\") }."
            );
        }

        if (message.length() > maxLength) {
            throw new InvalidUserDataException(
                "GRT-003 Invalid greeting configuration for "
                + getPath()
                + ": greeting.message length (" + message.length()
                + ") exceeds greeting.maxLength (" + maxLength + "). "
                + "Shorten the message or raise maxLength."
            );
        }

        getLogger().lifecycle("GREETING_CONFIG_OK=" + message);
    }
}
~~~

Points to examine carefully:

1. `@Input` informs Gradle that these properties belong to the task input model. A missing-value property is caught by Gradle's input validation before `TaskAction`.
2. `Property.get()` is called inside the task action, **not** inside plugin `apply`, because by then the consumer has finished configuring.
3. `message.isBlank()` is a supported Java API on JDK 17.
4. Errors carry **fixed codes**, task path, property, and a fix example.
5. Error `GRT-003` reveals only the length rather than dumping the message content.
6. The task creates no output files and does not claim to be cacheable. It runs validation and prints a lifecycle log when executed.
7. This is **task execution-time domain validation**. Running `help` can still succeed even when the consumer sets a blank message; the error surfaces only when the task is requested or wired into another task.

### 6.8. `GreetingPlugin.java`

~~~java
package dev.example.gradle;

import org.gradle.api.Plugin;
import org.gradle.api.Project;

public class GreetingPlugin implements Plugin<Project> {
    @Override
    public void apply(Project project) {
        GreetingExtension extension =
            project.getExtensions().create(
                "greeting", GreetingExtension.class
            );

        extension.getMessage().convention("Hello from Gradle");
        extension.getMaxLength().convention(40);

        project.getTasks().register(
            "verifyGreeting",
            VerifyGreetingTask.class,
            task -> {
                task.setGroup("verification");
                task.setDescription(
                    "Validates the greeting plugin configuration"
                );

                // Wire Provider instead of evaluating prematurely.
                task.getMessage().set(extension.getMessage());
                task.getMaxLength().set(extension.getMaxLength());
            }
        );
    }
}
~~~

**API analysis:**
- `Plugin<Project>`: plugin for a Gradle Project, not a Settings/Gradle init target.
- `extensions.create` registers the public `greeting` DSL block.
- `convention` sets defaults that consumers can `set`.
- `tasks.register` returns a `TaskProvider`, using task configuration avoidance.
- `task.getMessage().set(extension.getMessage())` passes the **Provider** from extension to task input, keeping it lazy.
- Uses no `afterEvaluate` and calls no `get()` inside `apply`.
- The plugin intentionally **does not** apply `java`: a project needing no Java can still use this validation task.
- If a plugin requires integration with the Java plugin, apply the required plugin or use `pluginManager.withPlugin` per contract to avoid plugin-order dependency.

### 6.9. Consumer `app/build.gradle.kts`

~~~kotlin
plugins {
    id("dev.example.greeting")
    application
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

application {
    mainClass.set("demo.app.App")
}

greeting {
    message.set("Hello Gradle")
    maxLength.set(40)
}

// When app:check is called, verify plugin configuration.
tasks.named("check") {
    dependsOn("verifyGreeting")
}
~~~

Here:
- `application` applies Java plugin conventions and creates `run`/`check` tasks.
- The `greeting` typed Kotlin accessor is generated because the plugin was applied in the `plugins` block.
- `check` explicitly depends on `verifyGreeting`. This is the sample's policy; Gradle does not automatically attach all custom plugin tasks to `check`.
- `run` **does not** automatically depend on `verifyGreeting`. If business rules demand validated configuration before running the app, wire the task dependency or validate inside the task actually consuming the config.

### 6.10. Java main `app/src/main/java/demo/app/App.java`

~~~java
package demo.app;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println(
            "APP_JAVA_FEATURE=" + Runtime.version().feature()
        );
        System.out.println("ARG_COUNT=" + args.length);
    }
}
~~~

With a real Java 17 toolchain and two arguments, stdout of Java `main`:

~~~text
APP_JAVA_FEATURE=17
ARG_COUNT=2
~~~

The runtime feature version is measured directly. If running the app with a shell `java` from a JDK other than 17, the first line reflects that JDK.

### 6.11. Running the lab

From root:

~~~bash
./gradlew --version
./gradlew projects
./gradlew :app:tasks --all

# Plugin with valid configuration.
./gradlew :app:verifyGreeting

# Java/Application check also pulls in the verify task.
./gradlew :app:check

# Java 17 app.
./gradlew -q :app:run --args="alpha beta"

# Test and build the plugin-producing build.
./gradlew :build-logic:test
./gradlew :build-logic:build
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat --version
.\gradlew.bat :app:verifyGreeting
.\gradlew.bat :app:check
.\gradlew.bat -q :app:run --args="alpha beta"
.\gradlew.bat :build-logic:test
~~~

Lifecycle log line printed by the verify task when executed:

~~~text
GREETING_CONFIG_OK=Hello Gradle
~~~

`--quiet` suppresses lifecycle logs; do not expect this line when running `-q :app:verifyGreeting`. Java `main` still prints the two lines shown earlier, aside from environment-dependent Gradle warnings/logging.

### 6.12. Three intentional error configurations

**A. Blank message:** replace the `greeting` block with:

~~~kotlin
greeting {
    message.set("   ")
    maxLength.set(40)
}
~~~

Running `./gradlew :app:verifyGreeting` produces the exact exception **message**:

~~~text
GRT-001 Invalid greeting configuration for :app:verifyGreeting: greeting.message must contain non-whitespace text. Set greeting { message.set("Hello") }.
~~~

**B. Invalid maxLength:**

~~~kotlin
greeting {
    message.set("Hello")
    maxLength.set(0)
}
~~~

Message:

~~~text
GRT-002 Invalid greeting configuration for :app:verifyGreeting: greeting.maxLength must be between 1 and 120 (received 0). Set greeting { maxLength.set(40) }.
~~~

**C. Message longer than limit:**

~~~kotlin
greeting {
    message.set("Hello from Gradle")
    maxLength.set(5)
}
~~~

The string `Hello from Gradle` has 17 UTF-16 code units, producing the message:

~~~text
GRT-003 Invalid greeting configuration for :app:verifyGreeting: greeting.message length (17) exceeds greeting.maxLength (5). Shorten the message or raise maxLength.
~~~

These are **three mutually exclusive options**; do not paste all three into the lab file at once. Gradle's error formatting around the exception message varies by Gradle version; only the message emitted by the Java code in section 6.7 is fixed.

### 6.13. Verifying Java independently of Gradle

From root, Linux/macOS:

~~~bash
mkdir -p build/manual
javac -encoding UTF-8 -d build/manual \
    app/src/main/java/demo/app/App.java
java -cp build/manual demo.app.App alpha beta
~~~

PowerShell:

~~~powershell
New-Item -ItemType Directory -Force build/manual | Out-Null
javac -encoding UTF-8 -d build/manual app/src/main/java/demo/app/App.java
java -cp build/manual demo.app.App alpha beta
~~~

When the shell JVM is JDK 17, stdout:

~~~text
APP_JAVA_FEATURE=17
ARG_COUNT=2
~~~

This command verifies only Java source/runtime and **does not** verify Gradle plugin registration or TestKit. To be sure Gradle build logic works, run the Wrapper tasks above.

## 7. When should validation happen early inside `Plugin.apply`?

If an invariant is already guaranteed the moment the plugin is applied, failing fast can be appropriate. For instance, a plugin meant only for subprojects and never for root:

~~~java
@Override
public void apply(Project project) {
    if (project == project.getRootProject()) {
        throw new InvalidUserDataException(
            "GRT-010 Plugin 'dev.example.greeting' must be "
            + "applied to a subproject, not root project '"
            + project.getName() + "'. "
            + "Move the plugin ID to app/build.gradle.kts."
        );
    }

    // Register extensions/tasks.
}
~~~

This is an **alternative fragment**, not applied to the lab's `GreetingPlugin` (the lab does not require subproject-only usage). Never invent an unnecessary "subproject-only" rule that limits plugin reusability.

How to tell when the error triggers:

~~~bash
# If it fails at application/configuration, help fails too.
./gradlew help

# If it fails inside the verify task action, only invoking verify triggers it.
./gradlew :app:verifyGreeting
~~~

"Fail fast" means **failing as soon as enough data exists and before producing corrupt output**, not "reading every property eagerly inside `Plugin.apply`."

## 8. Gradle Problems API for structured errors

Gradle's **Problems API** provides structured diagnostics:
- `ProblemGroup`/`ProblemId` to classify and group issues.
- `ProblemReporter.report(...)` for recoverable warnings.
- `ProblemReporter.throwing(...)` for fatal problems paired with an exception.
- `details(...)`, `solution(...)`, `documentedAt(...)`, optional `AdditionalData`.
- Output through CLI, IDE/Tooling API, and the HTML Problems report when problems are reported.
- `--warning-mode=all` shows more detailed warnings in the console.

**Version requirement:** this is a modern Gradle API that has evolved across releases. Plugins supporting older Gradle versions must check version/Javadoc or keep a compatible `InvalidUserDataException` path. Never compile against a new Problems API while advertising support for Gradle versions lacking those classes.

### 8.1. Injecting `Problems` into a task

Java fragment illustrating a separate class:

~~~java
import javax.inject.Inject;

import org.gradle.api.DefaultTask;
import org.gradle.api.GradleException;
import org.gradle.api.problems.ProblemId;
import org.gradle.api.problems.Problems;
import org.gradle.api.tasks.TaskAction;

public abstract class ExampleProblemTask extends DefaultTask {
    private final Problems problems;

    @Inject
    public ExampleProblemTask(Problems problems) {
        this.problems = problems;
    }

    @TaskAction
    public void demonstrate() {
        ProblemId id = problems.getGroups()
            .getGradle()
            .getBuildDefinition()
            .problemId("Greeting configuration is invalid");

        throw problems.getReporter().throwing(
            new GradleException("Invalid greeting configuration"),
            id,
            spec -> spec
                .details("The greeting message is missing")
                .solution(
                    "Set greeting.message in build.gradle(.kts)"
                )
        );
    }
}
~~~

This is **not an extra file required to run the lab**. To use it, add a package, place the class in plugin sources, register the task, and replace `demonstrate()` with real validation; the code above intentionally always fails.

- `ProblemId` must be stable and describe **the category of problem**, never embedding variable messages/project names/dynamic values into the ID.
- `Gradle > Build Definition` is an appropriate group for invalid build/plugin configuration.
- `throwing(...)` binds an exception to a structured problem so IDEs/Tooling API have rich context.
- `report(...)` is for recoverable warnings that do not fail the build by default.
- For a single issue, report it **only once**; avoid calling both reporter and `logger.warn`.

### 8.2. Deprecation warnings with the Problems API

A plugin migrating from `greeting.text` to `greeting.message` can emit a warning:

~~~kotlin
val warningId = problems.groups.gradle.buildDefinition
    .problemId("Legacy greeting DSL is used")

problems.reporter.report(warningId) {
    details("greeting.text is deprecated")
    solution("Use greeting.message instead")
}
~~~

This is an **illustrative Kotlin snippet** assuming `problems` is already injected into the class; it is not a standalone `build.gradle.kts` file. Per Problems API guidelines, `Gradle > Deprecation` is reserved for **Gradle core deprecations**, so custom plugins must not report into that reserved group. Use an appropriate group such as Build Definition or a plugin-specific group.

Warnings may not print in full to the default console, appearing instead in the Problems HTML report; to view warnings:

~~~bash
./gradlew :app:verifyGreeting --warning-mode=all
~~~

When problems occur, Gradle normally creates a report at `build/reports/problems/problems-report.html`; if no problems are reported, there is no reason the report must exist.

### 8.3. Security in error reporting

Never put full API tokens/passwords into exceptions or `AdditionalData`. Messages should name only the key, valid requirement, and remediation:

~~~text
GRT-030 Publishing credentials are missing for target internal-repo.
Configure secret environment variables in your CI settings.
~~~

Never print raw tokens/secrets even under `--debug`. Logs can end up in CI artifacts, IDE telemetry, or centralized log storage.

## 9. Public API: what must remain stable?

A Gradle plugin's public contract includes:
- **Plugin ID**, plugin marker/descriptor, and supported target types.
- **Extension name**, public getters/setters, and `Property<T>` return types.
- **Task names/types**, CLI options, expected inputs/outputs.
- **Behavioral defaults**, task dependencies, and output paths/formats.
- **Error IDs** if documented, deprecation warnings, and migration behavior.
- **Minimum Gradle/JVM**, third-party plugin integration, and classpath requirements.

### Changes considered breaking

| Change | Risk |
| --- | --- |
| Removing `dev.example.greeting` ID | Existing consumers fail to apply the plugin. |
| Renaming DSL `greeting` to `salutation` | Kotlin/Groovy scripts fail. |
| Changing `getMessage(): Property<String>` to `String getMessage()` | Source/binary signature breaking. |
| Tightening `maxLength` from 120 down to 20 | Previously valid configurations suddenly fail. |
| Changing `message.convention(...)` | Outputs change even when consumers touch nothing. |
| Renaming `verifyGreeting` to `validateGreeting` | CI pipelines fail with Task not found. |
| Adding `check.dependsOn(verifyGreeting)` inside the plugin | Many builds run extra work and may fail or slow down. |
| Changing report output path | Scripts and artifact consumers look for the old path. |
| Raising plugin Java bytecode target from 11 to 17 | JVM 11 runtime cannot load plugin classes. |
| Calling a Gradle API added only in newer versions | Older Wrappers fail with `NoSuchMethodError`/`NoClassDefFoundError`. |
| Changing error code `GRT-001` | Support scripts/tests depending on the code can break. |

Do not treat **the exact exception stacktrace text** as public API. Wording can be improved while keeping semantic categories, error codes, and actionable details intact.

### Gradle public API vs. internal API

Use APIs documented by Gradle as public, such as `org.gradle.api.Plugin`, `Project`, `Property`, `TaskProvider`, and appropriate task annotations. Avoid relying on `org.gradle.internal.*`/unpublished implementation details: those classes can change without compatibility guarantees.

Also watch out for:
- `@Incubating`: API under active evolution, subject to change before stabilizing.
- `@Deprecated`: API with a replacement path; consult the Upgrade Guide/Timeline.
- Gradle plugin API versions/variants when supporting multiple Gradle versions.
- ABI of any external libraries bundled by the plugin.

**Do not confuse** the `@Internal` task annotation with "Gradle internal API." `@Internal` on a task property tells Gradle not to track it as an input/output and must be used accurately; never use it to hide a property that actually affects outputs.

## 10. API migration: renaming `text` to `message` safely

Suppose an older plugin version used:

~~~kotlin
greeting {
    text.set("Hello")
}
~~~

The new version wants:

~~~kotlin
greeting {
    message.set("Hello")
}
~~~

Removing `getText()` immediately breaks all existing scripts. A transitional solution is an alias.

### 10.1. Keeping the old getter as an alias

Replace **the entire `GreetingExtension.java`** in the lab with:

~~~java
package dev.example.gradle;

import org.gradle.api.provider.Property;

public abstract class GreetingExtension {
    public abstract Property<String> getMessage();

    public abstract Property<Integer> getMaxLength();

    @Deprecated
    public Property<String> getText() {
        return getMessage();
    }
}
~~~

Both `text` and `message` point to **the same backing Property**:
- Old consumers calling `text.set(...)` still assign the logical value.
- New consumers calling `message.set(...)` work.
- Java/Kotlin code importing the class can still call `getText()`.
- `@Deprecated` flags Java compile-time usage of the old API; it **does not automatically emit** a Gradle DSL runtime warning. If desired, add a controlled Problems warning.

**Never paste two versions of `GreetingExtension.java` with the same name into one project**.

### 10.2. Release plan

| Phase | Action | Consumer experience |
| --- | --- | --- |
| v1.x | `text` is the primary property. | Old builds run. |
| v2.0 transition | Add `message`, keep `text` alias, provide migration docs. | Both old and new syntaxes work. |
| v2.x | Emit warnings/track usage, test both across supported versions. | Time to update build scripts. |
| v3.0 if policy allows | Remove alias after announced deadline. | Clear breaking change in a major release. |

This is an **illustrative plan**, not the release history of the lab plugin.

### 10.3. Changing the plugin ID

To transition from `dev.example.greeting` to `dev.example.build-greeting`, you can register both IDs in `gradlePlugin.plugins` during the transition:

~~~kotlin
create("legacyGreeting") {
    id = "dev.example.greeting"
    implementationClass = "dev.example.gradle.GreetingPlugin"
}

create("newGreeting") {
    id = "dev.example.build-greeting"
    implementationClass = "dev.example.gradle.GreetingPlugin"
}
~~~

This is an **alternative configuration fragment**; do not paste alongside the lab's `create("greeting")` where it would cause duplicate IDs. If a consumer applies **both IDs**, Gradle can invoke the implementation via both IDs, colliding on extension/task registration. Design idempotence guards or a policy preventing double application, and test that scenario. Sharing an implementation class does not guarantee Gradle invokes `apply` only once across two different plugin IDs.

## 11. Avoiding plugin-order dependencies

A plugin should work regardless of whether users place it before or after the plugins it integrates with.

If the **Java plugin is strictly required**, apply it inside `Plugin.apply`:

~~~java
@Override
public void apply(Project project) {
    project.getPluginManager().apply("java");
    // Register Java conventions.
}
~~~

This snippet is for another plugin, **not the default `GreetingPlugin`** (the lab plugin does not need to apply Java itself).

If integrating **only when the Java plugin is present**, use a callback:

~~~java
project.getPluginManager().withPlugin(
    "java",
    applied -> {
        project.getLogger().info(
            "Java plugin available for optional integration."
        );
    }
);
~~~

`withPlugin` handles both when the plugin was already applied and when it is applied later. Real code configures tasks/extensions via public APIs rather than just logging. Use plugin-manager callbacks instead of `afterEvaluate` to guess ordering.

### Another plugin's task names are not automatically stable

If another plugin exposes a public extension DSL, configure through that extension. If task wiring is needed, prefer task types/public interfaces over hardcoding undocumented task names. Upgrading a third-party plugin can rename generated tasks; tests must verify integration.

## 12. The Provider API makes plugins extensible and less prone to timing bugs

| API | Meaning | Compatibility notes |
| --- | --- | --- |
| `convention(value)` | Default if consumer has not set one. | Easily overridden. |
| `set(value)` | Explicit assignment. | Wins over convention. |
| `set(provider)` | Wires a lazy source. | Does not resolve immediately. |
| `get()` | Resolves value. | Avoid in `apply` before consumer configuration. |
| `getOrNull()`/`getOrElse(...)` | Nullable/fallback read. | Do not mask missing required inputs. |
| `finalizeValue()` | Resolves immediately and locks property. | Easily too early. |
| `finalizeValueOnRead()` | Locks lazily on first read. | Good for staged configuration. |
| `disallowChanges()` | Blocks direct changes; can still follow Provider until finalized. | Document lock timing. |
| `disallowUnsafeRead()` | Prevents unsafe reads during project configuration. | Helps guard against premature reads. |

Consumer example:

~~~kotlin
greeting {
    message.set(
        providers.gradleProperty("teamGreeting")
            .orElse("Hello")
    )
}
~~~

Or environment:

~~~kotlin
greeting {
    message.set(
        providers.environmentVariable("TEAM_GREETING")
            .orElse("Hello")
    )
}
~~~

The Provider API declares a dependency on Gradle properties/environment rather than arbitrarily calling `System.getenv` inside plugin code. This lets Gradle track configuration inputs and supports the Configuration Cache.

**Never call `extension.getMessage().finalizeValue()` inside `apply`** just to "prevent any changes," because the consumer still has DSL lines following. Changing when a value locks is also a behavioral API change and requires tests.

## 13. Task inputs, outputs, and the Configuration Cache

A plugin producing a report file rather than only validating needs clear declarations:

~~~java
public abstract class GenerateGreetingReportTask extends DefaultTask {
    @Input
    public abstract Property<String> getMessage();

    @OutputFile
    public abstract RegularFileProperty getReportFile();

    @TaskAction
    public void generate() {
        // Write deterministic report from declared inputs.
    }
}
~~~

This is a **fragment**, missing imports/package and actual generation code; not a standalone runnable file.

In production:
- `@Input` for values affecting output.
- `@OutputFile`/`@OutputDirectory` for outputs.
- `@Optional` for genuinely optional fields; avoid marking required inputs optional just to suppress errors.
- `@Nested` for structured beans Gradle must track.
- `@Internal` only for properties that **do not affect** outputs/up-to-date model.
- Use output Providers so consumers read results without hardcoding paths.

An anti-pattern:

~~~java
@TaskAction
public void executeTask() {
    String secret = getProject().getProperties()
        .get("mySecret").toString();
    // Uses Project model inside task action.
}
~~~

This is a **counter-example**, prone to violating the Configuration Cache and leaking secrets. Wire `Property`/`Provider` during configuration, and let the task action read only declared inputs. Never put passwords into `@Input` and log them: tracking, sensitivity, and secret handling all require dedicated policies.

### Changing output paths can break consumers

If `build/reports/greeting.txt` moves to `build/generated/greeting.json`, consumers copying the old file break. Provide a `reportFile` property with a convention, a migration timeline, tests using the output Provider, and release notes. Do not simply say "method signatures did not change, so it's backward-compatible."

## 14. Gradle TestKit: testing both success and failure

Gradle TestKit uses `GradleRunner` to run a **real fixture Gradle build** inside a temporary directory. It tests plugin ID resolution, extension DSL, task setup, error messages, and outputs; this test layer is far more valuable than just instantiating Java objects with `new`.

`java-gradle-plugin` generates metadata so `withPluginClasspath()` supplies the plugin-under-test to the fixture build. The JUnit Jupiter runtime is declared in the lab's `build-logic/build.gradle.kts`.

### 14.1. `GreetingPluginFunctionalTest.java`

~~~java
package dev.example.gradle;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

import org.gradle.testkit.runner.BuildResult;
import org.gradle.testkit.runner.GradleRunner;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import static org.junit.jupiter.api.Assertions.assertTrue;

class GreetingPluginFunctionalTest {
    @TempDir
    Path projectDir;

    private void createFixture(String value) throws IOException {
        Files.writeString(
            projectDir.resolve("settings.gradle"),
            "rootProject.name = 'fixture'\n"
        );

        Files.writeString(
            projectDir.resolve("build.gradle"),
            "plugins { id 'dev.example.greeting' }\n"
                + "greeting {\n"
                + "    message.set('" + value + "')\n"
                + "    maxLength.set(40)\n"
                + "}\n"
        );
    }

    @Test
    void succeedsWithValidConfiguration() throws Exception {
        createFixture("Hello TestKit");

        BuildResult result = GradleRunner.create()
            .withProjectDir(projectDir.toFile())
            .withPluginClasspath()
            .withArguments("verifyGreeting", "--console=plain")
            .build();

        assertTrue(
            result.getOutput().contains(
                "GREETING_CONFIG_OK=Hello TestKit"
            )
        );
    }

    @Test
    void failsWithClearMessageForBlankValue() throws Exception {
        createFixture("   ");

        BuildResult result = GradleRunner.create()
            .withProjectDir(projectDir.toFile())
            .withPluginClasspath()
            .withArguments("verifyGreeting", "--console=plain")
            .buildAndFail();

        String output = result.getOutput();
        assertTrue(output.contains("GRT-001"));
        assertTrue(
            output.contains(
                "greeting.message must contain non-whitespace text"
            )
        );
        assertTrue(
            output.contains(
                "Set greeting { message.set(\"Hello\") }"
            )
        );
    }
}
~~~

Analysis:
- `@TempDir` allocates an isolated fixture directory per test.
- The test fixture uses **Groovy DSL** `build.gradle` to confirm a Java-written plugin also applies from Groovy; the lab's main consumer uses Kotlin DSL.
- `withPluginClasspath()` gets the plugin-under-test from `java-gradle-plugin` metadata.
- `build()` expects success; `buildAndFail()` expects failure.
- Tests assert stable code `GRT-001` and actionable text, **not** the entire verbatim stacktrace/Gradle console frame.
- `createFixture` interpolates test-controlled fixed strings; never pass unescaped input containing apostrophes into a Groovy script.
- TestKit may download Gradle distributions/repositories if uncached, so CI must prepare network or caches.

### 14.2. Running tests

~~~bash
./gradlew :build-logic:test
./gradlew :build-logic:build
./gradlew :app:verifyGreeting
./gradlew :app:check
~~~

**Distinguishing failures:** if the TestKit fixture fails to download plugins/runtime/JUnit because a repository is unreachable, that is an environment failure; do not alter expected `GRT-001` just to make tests green. Inspect the cause and test reports.

### 14.3. Have at least three test layers

| Layer | Target |
| --- | --- |
| Domain validator unit tests | Blank, max length, bounds, message formatting. |
| TestKit functional tests | Applying ID, DSL, Provider wiring, tasks, success/fail, output. |
| Consumer compatibility matrix | Multiple Gradle/JDK versions, Groovy/Kotlin, plugin order, config cache, and published artifacts. |

A single "build successful" functional test does not prove every API migration works. Add tests for **legacy aliases**, task outputs, and errors when applied across different projects/DSLs.

## 15. Gradle/JDK and tooling compatibility matrix

Plugin authors must publish and test a **version range**, not just the Gradle on their current laptop.

| Axis | Test cases to include |
| --- | --- |
| Gradle runtime | Minimum supported Gradle, current stable, upcoming target version. |
| Daemon JVM | Minimum supported JVM for the plugin and a newer Gradle-supported JVM. |
| Plugin compile bytecode | Java target compatible with consumer JVMs. |
| App compile toolchain | Application contract, may differ from Daemon JVM. |
| Kotlin/Groovy consumer | `build.gradle.kts` and `build.gradle`. |
| Plugin application order | Required/optional plugins before and after your custom plugin. |
| Missing/invalid values | Blank message, `maxLength` 0/121, missing required property. |
| Cache | `--configuration-cache` run 1/run 2, task up-to-date/output tracking. |
| Build structure | Single/multi-project, included build plugin resolution. |
| Release migration | Old DSL alias, new DSL name, stable task paths. |

### Running TestKit against a chosen Gradle version

~~~java
GradleRunner.create()
    .withProjectDir(projectDir.toFile())
    .withPluginClasspath()
    .withGradleVersion("9.2.0")
    .withArguments("verifyGreeting")
    .build();
~~~

This is an **API fragment** assuming `projectDir` and plugin-under-test are set up. It may download the matching Gradle distribution and **does not prove** the plugin supports that version merely by calling `withGradleVersion`. APIs/plugin dependencies compiled on newer Gradle can fail on older runtimes; test in earnest and use compatibility adapters/variants if needed.

### Distinguishing three Java versions

1. **JVM running the Gradle Daemon**: must be able to load plugin bytecode.
2. **JDK compiling the plugin**: `java-gradle-plugin`/JavaCompile target in `build-logic`.
3. **Toolchain compiling/running the Java application**: selected by `app/java.toolchain`.

A plugin compiled to class-file major 61 (Java 17) cannot run on JVM 11, regardless of whether the app targets Java 11 or 17. This is a **binary compatibility contract**, not a minor build tool detail.

## 16. Semantic versioning and migration

A reference policy:
- **PATCH:** bugfixes that do not break documented API/behavior; improving error wording while keeping stable error codes.
- **MINOR:** adding properties/features with backward-compatible defaults, keeping aliases.
- **MAJOR:** may remove previously deprecated APIs with a clear migration guide.

Seemingly minor changes that can still be breaking:
- Changing default `message` alters outputs.
- Upgrading a warning to a fatal configuration-time failure.
- Making `check` automatically run a new task, slowing or failing CI.
- Changing task output paths/classifiers.
- Calling `Property.finalizeValue()` earlier than before.
- Raising minimum Gradle/JDK quietly.

### Aliasing old property `text` to `message`

**Replacement** version of `GreetingExtension.java`:

~~~java
package dev.example.gradle;

import org.gradle.api.provider.Property;

public abstract class GreetingExtension {
    public abstract Property<String> getMessage();

    public abstract Property<Integer> getMaxLength();

    @Deprecated
    public Property<String> getText() {
        return getMessage();
    }
}
~~~

`getText()` returns the same backing `Property`, so old DSL `text.set("Hi")` and new `message.set("Hi")` mutate the shared value. However, `@Deprecated` is a Java annotation; **it does not guarantee a Gradle warning in the DSL**. To surface warnings to users, add controlled Problems reporting/guides.

An illustrative migration policy:

| Phase | Policy |
| --- | --- |
| v1.x | `text` supported. |
| v2.x | Add `message`, keep `text` alias, encourage migration. |
| Later v2.x | Test both old/new DSL, document replacement and deadline. |
| v3.0 | Remove alias if policy allows breaking changes. |

Do not assume this is the actual version history of the lab; it is a sample deprecation schedule.

### Changing plugin ID

When migrating `dev.example.greeting` to `dev.example.build-greeting`, you can temporarily register **two plugin IDs**:

~~~kotlin
create("legacyGreeting") {
    id = "dev.example.greeting"
    implementationClass = "dev.example.gradle.GreetingPlugin"
}

create("newGreeting") {
    id = "dev.example.build-greeting"
    implementationClass = "dev.example.gradle.GreetingPlugin"
}
~~~

This is a **replacement snippet inside `gradlePlugin.plugins`**. If a consumer applies both IDs simultaneously, Gradle can register duplicate extensions/tasks. The plugin needs clear idempotence/guards plus a TestKit case for double application; sharing the same class does not ensure single application across two IDs.

## 17. Plugin order, Configuration Cache, and Gradle public APIs

### Do not depend on plugin ID order

If a plugin genuinely requires the Java plugin:

~~~java
@Override
public void apply(Project project) {
    project.getPluginManager().apply("java");
    // Then configure Java conventions.
}
~~~

This is a **snippet** for a plugin whose contract requires Java, not a replacement for the standalone lab `GreetingPlugin`.

If integrating **only when the Java plugin is present**, use a callback:

~~~java
project.getPluginManager().withPlugin(
    "java",
    applied -> {
        project.getLogger().info(
            "Java plugin available for optional integration."
        );
    }
);
~~~

Callbacks handle both when the Java plugin was applied beforehand and when it is applied afterward; avoid hardcoding `plugins` block order in consumers.

### Do not use Gradle internals

Avoid `org.gradle.internal.*` and undocumented implementation methods. Stick to documented public APIs and read Upgrade Guides. `@Incubating` APIs risk changing, and `@Deprecated` APIs require migration timelines.

### Avoid accessing the Project model from task actions

Counter-example:

~~~java
@TaskAction
public void run() {
    String value = getProject().getProperties()
        .get("teamGreeting").toString();
}
~~~

This is an **anti-pattern** for Configuration Cache/Isolated Projects and lacks input tracking. Wire `Property<String>` from `providers.gradleProperty(...)` during configuration and have the task read only its annotated input.

### Output/task APIs also need stability

If a plugin produces a report:

~~~java
public abstract class ReportTask extends DefaultTask {
    @Input
    public abstract Property<String> getMessage();

    @OutputFile
    public abstract RegularFileProperty getReportFile();

    @TaskAction
    public void generate() {
        // Write deterministic report from declared inputs.
    }
}
~~~

This Java snippet requires imports/package and a real implementation. Use `@OutputFile`, Provider wiring, and stable output paths/formats. Never annotate an output-affecting input with `@Internal` just to bypass Gradle validation, as caching could restore stale wrong reports.

## 18. Troubleshooting

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| `Plugin not found: dev.example.greeting` | Wrong ID/descriptor or missing `includeBuild("build-logic")` | Check `pluginManagement.includeBuild`, `gradlePlugin.plugins`, `implementationClass`. |
| `Class not found GreetingPlugin` | Package/`implementationClass` mismatch | Compare Java package/file path. |
| `Unresolved reference greeting` | Extension not registered, plugin not applied early | Use `plugins { id(...) }` and right extension name. |
| `Cannot change finalized property` | Property read/finalized before consumer `set` | Use `convention` and Provider wiring; avoid early `get()`. |
| `:app:verifyGreeting` missing | Plugin not applied on `:app` or task renamed | Check `:app:tasks --all` and version. |
| `help` passes yet `verify` fails | Domain validation lives in `TaskAction` | Intended in lab; run `verify` or wire to `check`. |
| `run` passes despite invalid greeting config | `run` does not depend on `verify` | Wire dependency if business logic requires it. |
| `No value has been specified for property` | Missing required `@Input` | Set convention or configure; do not mark `@Optional` carelessly. |
| `NoSuchMethodError` on Gradle upgrade | Plugin calls API differing from runtime version | Check public APIs/compatibility matrix. |
| `Unsupported class file major version` | Plugin bytecode requires newer JVM | Change target or upgrade supported Daemon JVM. |
| Problems warning not shown | Warnings may default to the report file | Run `--warning-mode=all` and open the Problems report. |
| Warning appears twice | Reported via both Reporter and `logger.warn` | Choose one reporting path. |
| `GRT-001` wording no longer matches test | Asserting verbatim full console output | Assert stable error code/semantic fields. |
| TestKit `withPluginClasspath` fails | Invalid plugin-under-test metadata/classpath | Use `java-gradle-plugin` and standard test deps. |
| TestKit cannot download Gradle/JUnit | Network/cache/CI environment | Separate infra failures from plugin failures. |
| Old DSL `text` missing | Old getter removed | Keep alias/deprecation migration. |
| Two plugin IDs backed by same class create duplicate tasks | Plugin applied twice via two IDs | Guard/idempotence + functional test. |
| Plugin only works when Java plugin comes first | Apply-order dependency | Apply required plugin or `withPlugin`. |
| Report task caches incorrectly | Missing declared inputs/outputs | `@Input`, `@OutputFile`, Providers. |
| Logs contain passwords/tokens | Exception dumps raw values | Name only the property key; redact secrets. |

## 19. Pre-release plugin checklist

- [ ] Plugin ID/extension/task names documented clearly.
- [ ] Public getters/property types have a backward-compatibility strategy.
- [ ] Defaults use `convention` if consumers need to override them.
- [ ] No premature input reads inside `Plugin.apply`.
- [ ] Clear separation between configuration-time validation and task-execution validation.
- [ ] Exceptions include code, project/task/property, expected value, and remediation.
- [ ] Problems API used for structured warnings/failures without duplicating logger calls.
- [ ] Errors never print secrets or sensitive `AdditionalData`.
- [ ] `@Input`/`@OutputFile`/`@Optional` used per true semantics.
- [ ] `tasks.register`/Providers support lazy configuration.
- [ ] Zero Gradle internal/undocumented APIs used.
- [ ] Plugin works across all meaningful application orders.
- [ ] Tests cover both Kotlin and Groovy consumer DSLs.
- [ ] Gradle TestKit success/failure tests assert error codes.
- [ ] Tested against Configuration Cache and committed Gradle/JDK versions.
- [ ] Minimum supported Gradle/JVM never bumped silently in a patch release.
- [ ] Migrations preserve aliases/deprecations where appropriate.
- [ ] Changelog calls out behavioral, task graph, and output changes.
- [ ] CI tests the published plugin JAR/artifact, not just source builds.
- [ ] Documentation lists diagnostic flags `--stacktrace`, `--info`, `--warning-mode=all`.

## 20. Self-check questions

1. Why is `InvalidUserDataException` appropriate for invalid user-supplied configuration?
2. Should `Plugin.apply` call `extension.getMessage().get()` immediately, and why or why not?
3. How does validation inside `@TaskAction` differ from errors inside `Plugin.apply` when running `./gradlew help`?
4. Does `@Input` automatically enforce a non-blank message rule?
5. Why should error messages include the task path and property path?
6. Should raw tokens ever go into Problems API `AdditionalData`?
7. How do `ProblemReporter.report` and `throwing` differ?
8. If a warning has been reported via the Problems API, should it also be logged again via `logger.warn`?
9. How does default `message.convention` differ from `set`?
10. Why can calling `finalizeValue()` early break consumer builds?
11. Is changing a plugin ID a breaking change?
12. How can changing a `Property<String>` getter to `String` break binary compatibility?
13. What benefit does keeping `getText() { return getMessage(); }` provide?
14. Does `@Deprecated` guarantee a console warning when users access the old property in DSL?
15. Why shouldn't you assert the entire Gradle stacktrace in TestKit?
16. Where does `withPluginClasspath()` obtain the plugin-under-test?
17. When is `buildAndFail()` used?
18. Does compiling the app with Java 17 mean the Gradle Daemon runs Java 17?
19. Why avoid `org.gradle.internal.*` in public plugins?
20. What bug does `pluginManager.withPlugin` prevent?
21. Which inputs/outputs must a report-generating task declare?
22. Can changing an output path be breaking even when Java method signatures are unchanged?
23. Does TestKit `withGradleVersion` alone guarantee compatibility?
24. Which axes belong in a Gradle/JDK/DSL compatibility matrix?
25. Should both old and new plugin IDs be applied simultaneously without testing idempotence?

## 21. Official Gradle documentation

- [Gradle — Binary Plugins](https://docs.gradle.org/current/userguide/implementing_gradle_plugins_binary.html): `java-gradle-plugin`, `Plugin<Project>`, extension/task design, and descriptors.
- [Gradle — Reporting Plugin Problems](https://docs.gradle.org/current/userguide/reporting_problems.html): `Problems`, `ProblemId`, `ProblemReporter.report`/`throwing`, HTML report.
- [Gradle — InvalidUserDataException](https://docs.gradle.org/current/javadoc/org/gradle/api/InvalidUserDataException.html): failures caused by invalid user-supplied build data.
- [Gradle — Public APIs](https://docs.gradle.org/current/userguide/public_apis.html): stability of public vs. internal APIs.
- [Gradle — General Best Practices](https://docs.gradle.org/current/userguide/best_practices_general.html): plugin order, applying conventions, and compatibility.
- [Gradle — Best Practices for Tasks](https://docs.gradle.org/current/userguide/best_practices_tasks.html): avoiding hardcoded undocumented task names.
- [Gradle — Lazy Configuration](https://docs.gradle.org/current/userguide/lazy_configuration.html): `Provider`, `convention`, `finalizeValueOnRead`.
- [Gradle — Gradle TestKit](https://docs.gradle.org/current/userguide/test_kit.html): `GradleRunner`, `withPluginClasspath`, `buildAndFail`.
- [Gradle — Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html): Gradle/JDK support.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): task action constraints and input tracking.
- [Gradle — Composite Builds](https://docs.gradle.org/current/userguide/composite_builds.html): `pluginManagement.includeBuild` in plugin development.
