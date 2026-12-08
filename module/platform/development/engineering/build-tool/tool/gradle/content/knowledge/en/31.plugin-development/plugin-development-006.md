# Plugin Coordination with pluginManager.withPlugin in Gradle Plugin Development

## 1. Why does a plugin need to coordinate with another plugin?

In a multi-module Gradle system, a team may write an internal plugin to standardize compilation tools, testing, and how applications run. Such a plugin does not necessarily want to turn every project into a Java project.

For example, a plugin `demo.plugin-coordination` has three policies:

- **When the Java plugin is present:** set Java 17 toolchain, UTF-8 encoding, and configure Gradle Test tasks to use JUnit Platform.
- **When the Application plugin is present:** add the JVM system property `demo.mode=coordinated` to the `run` task.
- **When neither Java nor Application is present:** do not automatically create `compileJava`, `test`, or `run`, and only provide a `coordinationReport` task reporting which plugins were detected.

The plugin must also work properly whether users write:

~~~groovy
plugins {
    id 'demo.plugin-coordination'
    id 'java-library'
}
~~~

or swap the order:

~~~groovy
plugins {
    id 'java-library'
    id 'demo.plugin-coordination'
}
~~~

Given both styles of declaration, a point-in-time check `hasPlugin('java')` is not enough. The solution is **`PluginManager.withPlugin`**: registering an action **right after a specific plugin has been applied**, regardless of whether that plugin arrives before or after.

This lesson belongs to the **Plugin Development** topic of **Build Tool Gradle**, titled **Plugin Coordination with pluginManager.withPlugin**. It uses the Gradle Groovy DSL, a binary plugin written in Groovy, Java 17, JUnit Jupiter, and Gradle TestKit. A complete project is included to test all three application-order cases: **before**, **after**, and **absent**.

### 1.1. Learning outcomes

After this lesson, you will:

1. Understand precisely when the `withPlugin` callback executes.
2. Distinguish `withPlugin`, `apply`, `hasPlugin`, `findPlugin`, `plugins.withId`, and `afterEvaluate`.
3. Configure extensions/tasks only once the model created by another plugin exists.
4. Combine `withPlugin` with `tasks.register`, `tasks.named`, and `configureEach` to avoid eager task configuration.
5. Use `JavaPluginExtension`, `JavaCompile`, `Test`, and `JavaExec` with the proper types.
6. Recognize classpath limits, API compatibility, and plugin IDs of external plugins.
7. Write a plugin in an included build `build-logic` and verify it across three Java/Application/plain modules.
8. Create Gradle TestKit tests ensuring the plugin works under multiple application orders.
9. Distinguish configuration-time callbacks from task actions and the Configuration Cache.
10. Diagnose missing plugins, unregistered tasks, missing toolchains/JUnit, and callbacks reading configuration too early.

**Prerequisites to run the demo:** a valid Gradle Wrapper, a Gradle version compatible with Java 17, JDK 17 available via toolchain or provisioning, and Maven Central access if JUnit dependencies are not yet cached. `./gradlew` commands apply to Linux/macOS; Windows PowerShell uses `.\gradlew.bat`.

## 2. Exact contract of PluginManager.withPlugin

Public Java API:

~~~java
void withPlugin(
    String pluginId,
    Action<? super AppliedPlugin> action
);
~~~

Scenarios:

| Plugin state when `withPlugin` is called | Behavior |
| --- | --- |
| Plugin **is already applied** | Callback executes **immediately** |
| Plugin **is not yet applied**, then is applied later | Callback executes **immediately after** the plugin is applied |
| Plugin **is never applied** | Callback **never runs** |
| Plugin ID is not on classpath/plugin resolution and is never applied | No automatic resolution occurs; callback simply stays registered waiting |
| Plugin is applied to a **different project** | The current project's callback does not trigger from another project's event |

Short example:

~~~groovy
project.pluginManager.withPlugin('java') { applied ->
    project.logger.lifecycle(
        'Detected plugin: ' + applied.id
    )
}
~~~

This is a **Gradle plugin/configuration logic snippet**, not a Java application. The `applied` parameter is an `AppliedPlugin` providing metadata like `id`; it is not an instance of `JavaPluginExtension` or `JavaCompile`.

### 2.1. What does "after the plugin is applied" mean?

When the callback executes, Gradle has completed **applying the observed plugin**. Extensions, configurations, and task registrations normally created by that plugin during its apply are already in the model.

**However:** that **does not mean the project has finished evaluation** or that the user has already configured every property further down in `build.gradle`.

Example:

~~~groovy
plugins {
    id 'application'
    id 'demo.plugin-coordination'
}

application {
    mainClass = 'demo.app.Main'
}
~~~

The custom plugin's `withPlugin('application')` callback may run **before** the `mainClass = ...` line inside `application { }` is evaluated. Thus you should **configure tasks lazily**, never calling `application.mainClass.get()` immediately just to read the final value.

### 2.2. When the custom plugin comes before Java

~~~text
1. Gradle applies demo.plugin-coordination
                   |
                   v
2. Plugin registers withPlugin("java")
                   |
                   v
3. java not present yet -> callback stored
                   |
                   v
4. java-library is applied
                   |
                   v
5. java-library brings the Java plugin into the project
                   |
                   v
6. Java plugin finishes apply
                   |
                   v
7. Callback runs, configures Java extension/tasks
~~~

Because the custom plugin does not apply Java itself, projects not using Java remain untouched.

### 2.3. When Java comes before the custom plugin

~~~text
1. Gradle applies application
                   |
                   v
2. Application applies the Java plugin
                   |
                   v
3. Plugins finish applying
                   |
                   v
4. Gradle applies demo.plugin-coordination
                   |
                   v
5. withPlugin("java") -> runs IMMEDIATELY
                   |
                   v
6. withPlugin("application") -> runs IMMEDIATELY
~~~

Note that the Application plugin includes Java capability, so the custom plugin receives **both** callbacks. This is optional coordination, not the same callback running twice.

### 2.4. Listeners belong to the target Project

Inside a class implementing `Plugin<Project>`:

~~~groovy
void apply(Project project) {
    project.pluginManager.withPlugin('java') {
        // Observe the Java plugin on this project.
    }
}
~~~

Do not register callbacks on `project.rootProject.pluginManager` when intending to observe `:lib` or `:app`. Root, library, and application each have their own model/plugin managers. Applying `java` to `:lib` does not trigger callbacks registered on the root project.

### 2.5. A plugin applied after a callback does not mean its tasks must run

`withPlugin` operates during **configuration**. It can set task properties, register providers, and declare models. It **does not execute** `compileJava`, `test`, or `run` by itself. Tasks execute only when included in the selected task graph after Gradle plans execution.

Do not equate "callback ran" with "task action ran." Nor should you expect the callback to print logs on every invocation: on a Configuration Cache hit, Gradle can reuse state without re-evaluating all plugin configuration.

## 3. Choosing the right API: withPlugin, apply, or snapshot checks

| API | Role | When Java is not present yet |
| --- | --- | --- |
| `pluginManager.withPlugin('java') { ... }` | Conditional listener, does not force-apply plugin | Waits for Java to be applied |
| `pluginManager.apply('java')` | Applies plugin by ID | Actively applies Java |
| `pluginManager.hasPlugin('java')` | Boolean **at the exact moment asked** | `false` |
| `pluginManager.findPlugin('java')` | Returns `AppliedPlugin` if already applied | `null` |
| `plugins.withId('java') { ... }` | Listener via `PluginContainer`, callback receives `Plugin` | Waits for plugin |
| `afterEvaluate { ... }` | Callback after project evaluation finishes | Not a plugin-specific listener |

### 3.1. When is `apply` better?

If a custom plugin is **exclusively for Java** and makes no sense without Java, applying Java can be part of its contract:

~~~groovy
class JavaRequiredPlugin implements Plugin<Project> {
    void apply(Project project) {
        project.pluginManager.apply('java')

        project.extensions.configure(JavaPluginExtension) {
            JavaPluginExtension ext ->
                ext.toolchain.languageVersion.set(
                    JavaLanguageVersion.of(17)
                )
        }
    }
}
~~~

This is only a **class illustration snippet**; a real compilable file needs package/imports/plugin project. Because `apply('java')` is mandatory, there is no need to use `withPlugin` just to wait for Java.

By contrast, this lesson's coordination plugin **can be used without Java**, so it does not actively apply Java.

### 3.2. Why is a one-shot `hasPlugin` easily order-dependent?

Anti-pattern:

~~~groovy
class FragileCoordinationPlugin implements Plugin<Project> {
    void apply(Project project) {
        if (project.pluginManager.hasPlugin('java')) {
            project.tasks.withType(JavaCompile).configureEach {
                options.encoding = 'UTF-8'
            }
        }
    }
}
~~~

If the custom plugin is applied **before** Java, `hasPlugin` is false and the configuration branch is never added. Flipping the plugin order makes it true, producing unstable behavior.

Replace with:

~~~groovy
class SafeCoordinationPlugin implements Plugin<Project> {
    void apply(Project project) {
        project.pluginManager.withPlugin('java') {
            project.tasks.withType(JavaCompile).configureEach {
                options.encoding = 'UTF-8'
            }
        }
    }
}
~~~

The two classes above are only for **comparing semantics**, not demo code to put in the main project.

### 3.3. Distinguishing `plugins.withId` and `withPlugin`

Both APIs observe a plugin ID and invoke a callback if the plugin is already present or applied later. The difference lies in **the callback parameter type**:

- `PluginManager.withPlugin`: callback receives `AppliedPlugin` (metadata about the applied plugin).
- `PluginContainer.withId`: callback receives the `Plugin` instance.

In this lesson, the plugin only needs to know **when the plugin capability becomes available** to configure extensions/tasks, so `project.pluginManager.withPlugin` expresses intent better.

Do not assume `applied` is a `JavaPlugin` instance or try to call `applied.java { }`. For the Java extension, use `project.extensions.configure(JavaPluginExtension)`.

### 3.4. Why not use `afterEvaluate` to work around ordering?

A block like:

~~~groovy
project.afterEvaluate {
    if (project.pluginManager.hasPlugin('java')) {
        project.tasks.named('compileJava') {
            options.encoding = 'UTF-8'
        }
    }
}
~~~

does not accurately express the real condition: **Java is applied**. It unnecessarily waits until the end of evaluation, easily depends on callback order, and undermines task configuration avoidance.

`withPlugin` combined with `tasks.withType(...).configureEach`/`tasks.named(...).configure` is normally clearer and more reliable. Only use other lifecycle hooks when genuinely required, understanding the Gradle version and testing thoroughly.

## 4. Coordinating Java and Application intentionally

The custom plugin registers **two independent listeners**:

~~~groovy
project.pluginManager.withPlugin('java') {
    // Configure Java-specific conventions.
}

project.pluginManager.withPlugin('application') {
    // Configure application-specific conventions.
}
~~~

Because the Application plugin applies the Java plugin, an Application project satisfies **both conditions**. A Java Library project satisfies only `java`. A project using only the custom plugin satisfies neither.

### 4.1. Choosing the right plugin ID

| What you need | Listener ID to use | Why |
| --- | --- | --- |
| Compile/test conventions for all Java projects | `java` | Both Java Library and Application apply the Java plugin |
| Conventions specific to Java Library API variants | `java-library` | Avoids forcing library model onto Application projects |
| Configuring the `run` task | `application` | The `run` task is provided by the Application plugin |
| Java Base conventions without requiring source sets | `java-base` when appropriate | Must verify the exact model existing at this level |
| Integrating an external plugin | Vendor's full plugin ID | Matches capability per that plugin's contract |

Do not listen for `java-library` if you want the same policy for `application`. Conversely, do not assume every JVM plugin applies `java`; plugins like `java-base` have narrower scope.

### 4.2. Task configuration avoidance is still necessary

`withPlugin` solves **when a plugin becomes available**; it does not automatically make task configuration lazy.

Inside the Java listener, write:

~~~groovy
project.pluginManager.withPlugin('java') {
    project.tasks.withType(JavaCompile).configureEach {
        options.encoding = 'UTF-8'
    }
}
~~~

`configureEach` applies configuration to `JavaCompile` tasks as they are configured, including tasks registered later. Do not realize all `JavaCompile` tasks just to set encoding.

For Application:

~~~groovy
project.pluginManager.withPlugin('application') {
    project.tasks.named('run', JavaExec).configure {
        systemProperty('demo.mode', 'coordinated')
    }
}
~~~

`tasks.named('run', JavaExec)` is valid **after** the Application plugin, because that plugin has already registered the `run` task. Doing the same in a project with only `java-library` would cause Gradle to report that task `run` does not exist.

### 4.3. Do not abuse `dependsOn`

`withPlugin('java')` should not automatically add:

~~~groovy
tasks.named('compileJava') {
    dependsOn(tasks.named('test'))
}
~~~

This snippet is an **anti-pattern**: the main compiler does not need to run tests before compiling, and doing so can create a task dependency cycle in the Java graph. To have CI run tests, choose `check`/`build` or appropriate verification tasks. Plugin coordination is **model configuration**, not forcing arbitrary task execution order by default.

### 4.4. Callbacks run after apply, yet user configuration may follow

In a build file:

~~~groovy
plugins {
    id 'java-library'
    id 'demo.plugin-coordination'
}

java {
    withSourcesJar()
}
~~~

The plugin callback may run before `java.withSourcesJar()` in the consumer build script. When providing a default for a property, use `Property.convention(...)`. When enforcing a policy, use `set(...)` intentionally; when needing the final user-configured value, use lazy Provider/wiring rather than early `get()`.

`withPlugin` does not automatically decide **precedence** among multiple plugins setting the same property. If plugin A sets Java 21 while plugin B sets Java 17, the outcome can depend on order or be rejected if the property was finalized. Agree on policy ownership and verify with functional tests.

## 5. Complete demo project structure

We build a Groovy binary plugin in included build `build-logic`. This plugin is used across three subprojects:

~~~text
with-plugin-lab/
├── settings.gradle
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
├── build-logic/
│   ├── settings.gradle
│   ├── build.gradle
│   └── src/
│       ├── main/groovy/demo/buildlogic/
│       │   ├── CoordinationPlugin.groovy
│       │   └── CoordinationReportTask.groovy
│       └── test/java/demo/buildlogic/
│           └── CoordinationPluginTest.java
├── lib/
│   ├── build.gradle
│   └── src/
│       ├── main/java/demo/lib/Greeting.java
│       └── test/java/demo/lib/GreetingTest.java
├── app/
│   ├── build.gradle
│   └── src/
│       ├── main/java/demo/app/Main.java
│       └── test/java/demo/app/MainTest.java
└── plain/
    └── build.gradle
~~~

**Gradle Wrapper:** the four real files must be generated using the Gradle Wrapper, never created as empty files. You can run `gradle wrapper` from the project root using a suitable installed Gradle distribution, then commit `gradlew`, `gradlew.bat`, and `gradle/wrapper`.

Parts:

| Component | Responsibility |
| --- | --- |
| `build-logic` | Plugin implementation, task type, and Gradle TestKit tests |
| `:lib` | Custom plugin applied **before** Java Library |
| `:app` | Application applied **before** custom plugin |
| `:plain` | Only custom plugin, no Java/Application |
| `CoordinationReportTask` | Typed task printing callback status |
| `Greeting` | Java 17 library class |
| `Main` | Java 17 application main class printing the system property set by the Application callback |

### 5.1. Root `settings.gradle`

~~~groovy
pluginManagement {
    includeBuild('build-logic')

    repositories {
        gradlePluginPortal()
    }
}

rootProject.name = 'with-plugin-lab'

include 'lib', 'app', 'plain'
~~~

`pluginManagement.includeBuild('build-logic')` lets the root build resolve plugin ID `demo.plugin-coordination` from the included build without publishing the plugin to a remote repository.

Do not confuse `build-logic` with a subproject `:build-logic`. It is **a separate Gradle build**. Therefore, to run `build-logic` tests from root, use `./gradlew -p build-logic test`; do not assume a root subproject task `:build-logic:test` exists.

### 5.2. `build-logic/settings.gradle`

~~~groovy
rootProject.name = 'build-logic'
~~~

### 5.3. `build-logic/build.gradle`

~~~groovy
plugins {
    id 'groovy-gradle-plugin'
}

repositories {
    gradlePluginPortal()
    mavenCentral()
}

gradlePlugin {
    plugins {
        coordination {
            id = 'demo.plugin-coordination'
            implementationClass = 'demo.buildlogic.CoordinationPlugin'
        }
    }
}

dependencies {
    testImplementation gradleTestKit()
    testImplementation 'org.junit.jupiter:junit-jupiter:5.12.0'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.12.0'
}

tasks.withType(Test).configureEach {
    useJUnitPlatform()
}
~~~

`groovy-gradle-plugin` lets you implement Gradle plugins in Groovy and brings along Gradle Plugin Development Plugin capabilities. `gradlePlugin { ... }` registers the plugin ID/implementation class so the root build and TestKit fixtures can apply it via `plugins { id 'demo.plugin-coordination' }`.

`gradleTestKit()` is a test dependency of the `build-logic` project. JUnit Jupiter/Platform Launcher belong to **the plugin project's tests**; they do not automatically become dependencies of the `:app` Java application.

## 6. Typed-input task to inspect callbacks without accessing Project at execution

File `build-logic/src/main/groovy/demo/buildlogic/CoordinationReportTask.groovy`:

~~~groovy
package demo.buildlogic

import org.gradle.api.DefaultTask
import org.gradle.api.provider.Property
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.TaskAction

abstract class CoordinationReportTask extends DefaultTask {
    @Input
    abstract Property<Boolean> getJavaDetected()

    @Input
    abstract Property<Boolean> getApplicationDetected()

    @TaskAction
    void printReport() {
        logger.quiet(
            'java=' + javaDetected.get() +
            ',application=' + applicationDetected.get()
        )
    }
}
~~~

Explanation:

- `@Input` marks properties read by the task action.
- `Property<Boolean>` is a managed Gradle property that can take a convention/default and be updated during configuration.
- `@TaskAction` runs when the task is selected, not immediately when the plugin is applied.
- The task action **does not directly access `project`/`rootProject`** and performs no file or network I/O. This improves Configuration Cache compatibility.
- The task only logs to stdout/logger and generates no output file; do not slap `@CacheableTask` on it arbitrarily or assume it is `UP-TO-DATE` merely because inputs are unchanged.

When the plugin has not detected Java or Application, the properties remain `false`. When a listener runs, it sets them to `true` before the task action executes.

## 7. Writing the binary plugin with two independent listeners

File `build-logic/src/main/groovy/demo/buildlogic/CoordinationPlugin.groovy`:

~~~groovy
package demo.buildlogic

import org.gradle.api.Plugin
import org.gradle.api.Project
import org.gradle.api.plugins.AppliedPlugin
import org.gradle.api.plugins.JavaPluginExtension
import org.gradle.api.tasks.JavaExec
import org.gradle.api.tasks.TaskProvider
import org.gradle.api.tasks.compile.JavaCompile
import org.gradle.api.tasks.testing.Test
import org.gradle.jvm.toolchain.JavaLanguageVersion

class CoordinationPlugin implements Plugin<Project> {
    @Override
    void apply(Project project) {
        TaskProvider<CoordinationReportTask> report =
            project.tasks.register(
                'coordinationReport',
                CoordinationReportTask
            ) { CoordinationReportTask task ->
                task.group = 'verification'
                task.description =
                    'Reports optional plugin coordination.'
                task.javaDetected.convention(false)
                task.applicationDetected.convention(false)
            }

        project.pluginManager.withPlugin('java') {
            AppliedPlugin applied ->
                project.extensions.configure(
                    JavaPluginExtension
                ) { JavaPluginExtension javaExtension ->
                    javaExtension.toolchain.languageVersion.set(
                        JavaLanguageVersion.of(17)
                    )
                }

                project.tasks.withType(JavaCompile).configureEach {
                    JavaCompile compiler ->
                        compiler.options.encoding = 'UTF-8'
                }

                project.tasks.withType(Test).configureEach {
                    Test test ->
                        test.useJUnitPlatform()
                }

                report.configure { CoordinationReportTask task ->
                    task.javaDetected.set(true)
                }
        }

        project.pluginManager.withPlugin('application') {
            AppliedPlugin applied ->
                project.tasks.named('run', JavaExec).configure {
                    JavaExec runTask ->
                        runTask.systemProperty(
                            'demo.mode',
                            'coordinated'
                        )
                }

                report.configure { CoordinationReportTask task ->
                    task.applicationDetected.set(true)
                }
        }
    }
}
~~~

This is a complete Groovy plugin when placed alongside the task type and `build-logic` files above.

### 7.1. Explaining each action

**Report task:** `tasks.register` creates a `TaskProvider` without calling the task action. Both properties use `convention(false)`.

**Java listener:** `withPlugin('java')` waits for the Java plugin. Once present, `JavaPluginExtension` exists; the callback selects the Java 17 toolchain. `tasks.withType(JavaCompile).configureEach` sets UTF-8 on all Java compile tasks, including those registered later. `tasks.withType(Test).configureEach` selects JUnit Platform; **it does not automatically add JUnit dependencies**.

**Application listener:** `withPlugin('application')` waits for the Application plugin. Once applied, the `run` task of type `JavaExec` is already registered; the callback uses `tasks.named('run', JavaExec).configure` to add the system property to `run`'s Java process.

**Does not force Java:** the custom plugin **never calls** `project.pluginManager.apply('java')`. Thus it can be applied to `:plain` without turning `plain` into a Java project.

**No cross-module coupling:** `project.pluginManager` and `project.tasks` always belong to the project currently applying the plugin. Java in `:lib` never triggers listeners in `:plain`.

### 7.2. Why not use `tasks.all` or `tasks.getByName`?

`tasks.all` can cause eager configuration; `getByName` retrieves the task instance prematurely. In the example:

- `register` creates a provider.
- `report.configure` adds configuration without running the task action.
- `withType(...).configureEach` supports lazy tasks.
- `tasks.named(...).configure` retrieves the named task's provider.
- Callbacks only register configuration rules, without resolving dependencies or reading source files during configuration.

This is a two-layer coordination: **`withPlugin` decides "when is the capability available?"**, while **`TaskProvider/configureEach` decides "when does the task need configuring?"**.

### 7.3. If the Java plugin was already applied, does the callback still run?

Yes. `withPlugin` does not only listen for future events; it **runs immediately** when the ID is already applied. If `CoordinationPlugin` is applied after `application`, both the Java and Application listeners run right inside the custom plugin's `apply(Project)`.

Therefore callbacks must be concise and avoid depending on extension properties users might set further down in the build script. In the example, the callback does not need `application.mainClass` at callback time; it simply attaches configuration to the `run` task.

## 8. Creating consumer modules with different plugin orders

### 8.1. `lib/build.gradle`: custom before Java

~~~groovy
plugins {
    id 'demo.plugin-coordination'
    id 'java-library'
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.12.0'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.12.0'
}
~~~

When the custom plugin is applied, `java` is absent, so the listener is registered. `java-library` then applies the Java plugin; at that moment the Java listener runs and configures toolchain/encoding/JUnit. There is no Application plugin, so the Application listener does not run.

`:lib:coordinationReport` prints:

~~~text
java=true,application=false
~~~

### 8.2. `app/build.gradle`: Application before custom

~~~groovy
plugins {
    id 'application'
    id 'demo.plugin-coordination'
}

repositories {
    mavenCentral()
}

dependencies {
    implementation project(':lib')

    testImplementation 'org.junit.jupiter:junit-jupiter:5.12.0'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.12.0'
}

application {
    mainClass = 'demo.app.Main'
}
~~~

Here Application and Java plugins were already applied before the custom plugin runs. Both `withPlugin` callbacks **execute immediately** upon registration.

`:app:coordinationReport` prints:

~~~text
java=true,application=true
~~~

Application task `run` receives system property `demo.mode=coordinated`. `implementation project(':lib')` supplies the Java library on the app's compile/runtime classpaths; that is a regular project dependency, not a listener.

### 8.3. `plain/build.gradle`: custom plugin standalone

~~~groovy
plugins {
    id 'demo.plugin-coordination'
}
~~~

This project has neither Java nor Application plugins. Thus the Java/Application callbacks **never run**, and the report task keeps both flags `false`.

`:plain:coordinationReport` prints:

~~~text
java=false,application=false
~~~

There is no `:plain:compileJava` or `:plain:run` by default. This proves the coordination plugin is truly **optional**, with no side effects applying other plugins.

### 8.4. Observing all three states

From root:

~~~bash
./gradlew -q :lib:coordinationReport
./gradlew -q :app:coordinationReport
./gradlew -q :plain:coordinationReport
~~~

Stdout from the three commands respectively:

~~~text
java=true,application=false
java=true,application=true
java=false,application=false
~~~

Do not mistake the three lines for a single task; each line is the result of one command. Try swapping plugin order in `lib` or `app` and re-running: if the plugin uses `withPlugin` properly, the output stays identical.

## 9. Complete Java 17 application/library sources

### 9.1. `lib/src/main/java/demo/lib/Greeting.java`

~~~java
package demo.lib;

public final class Greeting {
    private Greeting() {
    }

    public static String message(String rawName) {
        String name = rawName == null ? "" : rawName.strip();
        if (name.isEmpty()) {
            name = "bạn";
        }
        return "Xin chào, " + name + "!";
    }
}
~~~

This is compilable Java 17 source. `strip()` has been supported since Java 11. The library uses only the Java standard library and needs no external production dependencies.

### 9.2. `lib/src/test/java/demo/lib/GreetingTest.java`

~~~java
package demo.lib;

import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class GreetingTest {
    @Test
    void trimsName() {
        assertEquals("Xin chào, Linh!", Greeting.message(" Linh "));
    }

    @Test
    void usesFallbackForBlank() {
        assertEquals("Xin chào, bạn!", Greeting.message("   "));
    }

    @Test
    void usesFallbackForNull() {
        assertEquals("Xin chào, bạn!", Greeting.message(null));
    }
}
~~~

There are three JUnit Jupiter methods. `useJUnitPlatform()` was configured inside the Java listener, yet dependencies must still be declared in `lib/build.gradle`. `testRuntimeOnly` supplies JUnit Platform Launcher for modern Gradle versions.

### 9.3. `app/src/main/java/demo/app/Main.java`

~~~java
package demo.app;

import demo.lib.Greeting;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        String name = args.length == 0 ? "Gradle" : args[0];

        System.out.println(Greeting.message(name));
        System.out.println(
            "mode=" + System.getProperty("demo.mode", "absent")
        );
    }
}
~~~

`Main` prints two lines: the greeting from `lib` and the value of system property `demo.mode`. The coordination plugin configures that property for the **Gradle Application `run` task**, without altering Java program logic or the environment of every invocation.

### 9.4. `app/src/test/java/demo/app/MainTest.java`

~~~java
package demo.app;

import static org.junit.jupiter.api.Assertions.assertEquals;

import demo.lib.Greeting;
import org.junit.jupiter.api.Test;

class MainTest {
    @Test
    void seesLibraryClasses() {
        assertEquals("Xin chào, Mai!", Greeting.message(" Mai "));
    }
}
~~~

There is one JUnit test for `app`. It verifies the classpath between `app` and `lib` without running Java `main` or relying on mutable `System.out` in the test JVM.

### 9.5. Running tests per project

~~~bash
./gradlew :lib:test
./gradlew :app:test
./gradlew :lib:build :app:build
~~~

Provided JUnit/JDK can resolve, `:lib:test` runs 3 tests and `:app:test` runs 1 test. `:app:test` may need to build `:lib`'s production classes/JAR without automatically running `:lib:test`. `:plain` has no `test` task because Java is not applied.

From root:

~~~bash
./gradlew test
~~~

selects test tasks in subprojects that have them; the demo has 4 test methods in total. `:plain` does not get a `test` task.

### 9.6. Running Application and predicting exact stdout

~~~bash
./gradlew -q :app:run
./gradlew -q :app:run --args="Linh"
~~~

Without args, the Java program prints:

~~~text
Xin chào, Gradle!
mode=coordinated
~~~

With argument `Linh`, the Java program prints:

~~~text
Xin chào, Linh!
mode=coordinated
~~~

`-q` reduces Gradle lifecycle logs while still showing stdout from the Java process. This is stronger evidence than the boolean report: the `withPlugin('application')` callback genuinely configured the system property on the `run` task.

### 9.7. Manual `javac`/`java` check without going through the Gradle Application task

The product classes require no Maven libraries. On Linux/macOS from the project root:

~~~bash
mkdir -p manual/lib manual/app

javac -encoding UTF-8 \
    -d manual/lib \
    lib/src/main/java/demo/lib/Greeting.java

javac -encoding UTF-8 \
    -cp manual/lib \
    -d manual/app \
    app/src/main/java/demo/app/Main.java

java -cp "manual/lib:manual/app" demo.app.Main Linh
~~~

Stdout:

~~~text
Xin chào, Linh!
mode=absent
~~~

Reason: manual `java` does not use `:app:run`, so it does not receive `-Ddemo.mode=coordinated` from the custom plugin. The Java code falls back to default `absent`.

On Windows PowerShell, use `;` instead of `:` as the classpath separator:

~~~powershell
java -cp "manual\lib;manual\app" demo.app.Main Linh
~~~

The output is the same once classes are compiled into both directories. Run `javac` with JDK 17 and save sources as UTF-8 so Vietnamese characters render properly.

## 10. Gradle TestKit automatically verifies plugin order

The three manual report commands aid observation, yet a plugin shared across projects needs **functional tests** to catch regressions if someone replaces `withPlugin` with `hasPlugin` or starts applying Java unconditionally.

Gradle TestKit provides `GradleRunner` to run a fixture Gradle build inside a temporary directory. Because this is a **binary plugin** built with `groovy-gradle-plugin`/Gradle Plugin Development Plugin, `withPluginClasspath()` can inject the compiled plugin-under-test classpath into the fixture without publishing the plugin to a repository.

### 10.1. `build-logic/src/test/java/demo/buildlogic/CoordinationPluginTest.java`

~~~java
package demo.buildlogic;

import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import org.gradle.testkit.runner.BuildResult;
import org.gradle.testkit.runner.GradleRunner;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class CoordinationPluginTest {
    @TempDir
    Path fixtureDirectory;

    private BuildResult execute(String buildScript) throws IOException {
        Files.writeString(
            fixtureDirectory.resolve("settings.gradle"),
            "rootProject.name = 'fixture'\n",
            StandardCharsets.UTF_8
        );

        Files.writeString(
            fixtureDirectory.resolve("build.gradle"),
            buildScript,
            StandardCharsets.UTF_8
        );

        return GradleRunner.create()
            .withProjectDir(fixtureDirectory.toFile())
            .withArguments(
                "coordinationReport",
                "--quiet",
                "--stacktrace"
            )
            .withPluginClasspath()
            .build();
    }

    @Test
    void customPluginBeforeJavaPlugin() throws IOException {
        BuildResult result = execute(
            "plugins {\n" +
            "    id 'demo.plugin-coordination'\n" +
            "    id 'java-library'\n" +
            "}\n"
        );

        assertTrue(
            result.getOutput().contains(
                "java=true,application=false"
            )
        );
        assertNotNull(result.task(":coordinationReport"));
    }

    @Test
    void customPluginAfterApplicationPlugin() throws IOException {
        BuildResult result = execute(
            "plugins {\n" +
            "    id 'application'\n" +
            "    id 'demo.plugin-coordination'\n" +
            "}\n"
        );

        assertTrue(
            result.getOutput().contains(
                "java=true,application=true"
            )
        );
    }

    @Test
    void customPluginWithoutJavaOrApplication() throws IOException {
        BuildResult result = execute(
            "plugins {\n" +
            "    id 'demo.plugin-coordination'\n" +
            "}\n"
        );

        assertTrue(
            result.getOutput().contains(
                "java=false,application=false"
            )
        );
    }
}
~~~

This is a complete Java 17/JUnit test class **inside the `build-logic` project**, not a Java product test of `:app`. Each test receives its own `@TempDir`, writes the fixture's `settings.gradle` and `build.gradle`, and runs `GradleRunner`.

Three tests verify:

1. **Custom plugin before Java:** listener registers first, then triggers later.
2. **Custom plugin after Application:** Java/Application already applied, callbacks run immediately.
3. **Without Java/Application:** coordination plugin does not force-apply them; both flags remain false.

Beyond verifying the task exists, the tests assert the output line printed by the typed task action.

### 10.2. Running tests of the included build

From the demo root:

~~~bash
./gradlew -p build-logic test
~~~

This invokes `test` inside the included build `build-logic`, not a root task `:build-logic:test`. The report by convention is at:

~~~text
build-logic/build/reports/tests/test/index.html
~~~

All three TestKit test methods are expected to pass when plugin code, JUnit classpath, and the GradleRunner environment work. If any fail, inspect the fixture output and `--stacktrace` to distinguish plugin ID/classpath issues from callback timing.

### 10.3. What else should be tested beyond the three order tests?

The tests above prove **the callbacks fired properly**, but do not yet verify every actual Java/task configuration. In production, add fixture tests for:

- Java plugin applied → `JavaPluginExtension.toolchain.languageVersion` is 17.
- `JavaCompile` task needs UTF-8 → compile a source file containing accented characters.
- `Test` task → JUnit Jupiter tests are discovered and run via `useJUnitPlatform()`.
- Application plugin → `run` actually passes `demo.mode` and stdout has `mode=coordinated`.
- Only custom plugin → `compileJava` and `run` are not created.
- Multiple Gradle versions per support matrix → plugin stays compatible.
- Running twice with `--configuration-cache` → task action reads no mutable `Project` state.

Functional tests take time to spawn Gradle builds, so group by behavior and reuse fixture setup sensibly.

### 10.4. How does `withPluginClasspath()` differ from `pluginManager.withPlugin`?

Both APIs contain the word "Plugin" yet serve completely different purposes:

- **`GradleRunner.withPluginClasspath()`**: prepares the classpath for the **binary/precompiled plugin under test** inside a fixture build, allowing `plugins { id '...' }`.
- **`Project.pluginManager.withPlugin(...)`**: registers a listener to coordinate with **another plugin already/subsequently applied** in the configured `Project`.

If you test an **applied script plugin** `apply from: 'gradle/helper.gradle'`, TestKit does not give a script file a plugin ID automatically; the fixture must copy or reference that file. This demo is a binary plugin with a registered ID, so TestKit classpath injection fits cleanly.

## 11. Equivalent Kotlin DSL / Java plugin APIs

### 11.1. Kotlin DSL excerpt

In `build.gradle.kts` or a precompiled plugin where Gradle API types are available:

~~~kotlin
import org.gradle.api.plugins.JavaPluginExtension
import org.gradle.api.tasks.compile.JavaCompile
import org.gradle.jvm.toolchain.JavaLanguageVersion

pluginManager.withPlugin("java") {
    extensions.configure<JavaPluginExtension> {
        toolchain.languageVersion.set(JavaLanguageVersion.of(17))
    }

    tasks.withType<JavaCompile>().configureEach {
        options.encoding = "UTF-8"
    }
}
~~~

This is an **illustrative snippet**, not a standalone project file. If the Java plugin has not been applied yet, the callback waits; once Java appears, it configures the typed extension and compiler tasks. Do not blindly copy generated Kotlin DSL type-safe accessors into applied Kotlin scripts that do not support them.

### 11.2. Java binary plugin excerpt

~~~java
project.getPluginManager().withPlugin("java", applied -> {
    project.getExtensions().configure(
        JavaPluginExtension.class,
        ext -> ext.getToolchain()
            .getLanguageVersion()
            .set(JavaLanguageVersion.of(17))
    );
});
~~~

This is a **method-body fragment**, requiring a class implementing `Plugin<Project>`, imports, and a plugin project to compile. The contract is unchanged: the callback runs after the Java plugin is applied and never applies Java itself.

## 12. Integrating third-party plugins: timing does not solve classpath

### 12.1. Listeners do not fetch or resolve external plugins

Example:

~~~groovy
project.pluginManager.withPlugin('org.example.analysis') {
    // Runs only when that plugin is applied.
}
~~~

`org.example.analysis` is an **illustrative ID**, not a real external plugin. This callback specifies no version or repository. The user or another convention plugin must resolve and apply the plugin via supported means.

If a custom plugin **mandates** the external plugin, that is a different contract: it may need an `implementation` dependency in `build-logic` and an explicit `pluginManager.apply('vendor.id')`.

### 12.2. Vendor task types require the Gradle plugin classpath

If inside the callback you want:

~~~groovy
project.pluginManager.withPlugin('org.example.analysis') {
    project.tasks.withType(SomeVendorTask).configureEach {
        // Configure vendor task type.
    }
}
~~~

`SomeVendorTask` is a hypothetical type, not part of the Gradle API. It must be available on the appropriate **plugin compilation/runtime classpath**; an application's `implementation '...'` dependency does not make vendor types importable in Gradle plugin code.

For optional external integration, Gradle guides suggest considering `compileOnly` for the vendor API to avoid leaking a vendor implementation version onto the consumer classpath. However, `compileOnly` is not added at runtime, so you must guard type usage and set up TestKit fixtures containing the vendor plugin implementation when testing integration. For mandatory/pinned integration, `implementation` may fit, provided version conflicts are managed.

### 12.3. Plugin ID presence does not guarantee ABI compatibility

`withPlugin` solves **ordering and model availability**, not whether classes/methods in a newer vendor API remain compatible. If a plugin author compiles against API version A while a consumer applies incompatible version B, you can still hit `NoClassDefFoundError`, `NoSuchMethodError`, or task configuration failures.

Solution: declare a support matrix, stick to public APIs, choose proper dependency scopes, and run TestKit against supported vendor Gradle/plugin versions. Never treat ID availability as a substitute for binary-compatibility testing.

## 13. Combining multiple plugins: two listeners or nested listeners?

If both Java and an optional plugin must be present before performing a combined action:

~~~groovy
project.pluginManager.withPlugin('java') {
    project.pluginManager.withPlugin('org.example.analysis') {
        // Runs once both plugins have been applied.
    }
}
~~~

This is a structural snippet. If `analysis` was applied before Java, the inner listener sees it is already present and runs immediately when registered inside the Java callback. If `analysis` arrives after Java, the inner listener waits. When only two independent actions are needed, prefer **two sibling listeners** for clarity:

~~~groovy
project.pluginManager.withPlugin('java') {
    // Java conventions.
}

project.pluginManager.withPlugin('application') {
    // run conventions.
}
~~~

Do not use the placeholder plugin name `org.example.analysis` in a real demo unless you have a real plugin ID/implementation for it.

### 13.1. Callbacks can run "early" relative to user extension settings

`withPlugin` does not wait for the user to configure every property. Avoid:

~~~groovy
project.pluginManager.withPlugin('application') {
    def finalMainClass = project.extensions
        .getByType(ApplicationPluginExtension)
        .mainClass.get()

    // May fail if user has not set mainClass yet.
}
~~~

This is an **illustrative anti-pattern**: never call `.get()` before the user sets the property. Instead, use lazy task configuration/Providers or wire dependencies so values resolve when needed.

### 13.2. Configuring Java policy when multiple plugins intervene

If another shared convention wants Java 21 while the custom plugin sets 17:

~~~groovy
javaExtension.toolchain.languageVersion.set(
    JavaLanguageVersion.of(17)
)
~~~

`withPlugin` does not decide who wins. If the property is set/finalized by another policy, the plugin can conflict. For a user-overridable **default**, use `convention(JavaLanguageVersion.of(17))`. For a mandatory policy, use `set(...)` and document ownership clearly; CI must verify the final enforced policy.

### 13.3. `useJUnitPlatform` does not install JUnit for the consumer

Task configuration:

~~~groovy
tasks.withType(Test).configureEach {
    useJUnitPlatform()
}
~~~

only selects JUnit Platform; if `testImplementation`/`testRuntimeOnly` are missing, test execution will fail. Do not expect the core Java plugin or the coordination plugin to bring JUnit Jupiter API/engine/Launcher onto the test runtime automatically.

If a module uses TestNG, forcing `useJUnitPlatform` on every `Test` task can conflict with the user's chosen test framework. Organizations need a clear policy: either the plugin is JUnit-only or offers per-framework opt-in.

## 14. Debugging with the Gradle CLI

### 14.1. Which tasks exist in each project?

~~~bash
./gradlew :lib:tasks --all
./gradlew :app:tasks --all
./gradlew :plain:tasks --all
~~~

Expected:

| Task | lib | app | plain |
| --- | --- | --- | --- |
| `coordinationReport` | Yes | Yes | Yes |
| `compileJava` | Yes | Yes | No |
| `test` | Yes | Yes | No |
| `run` | No | Yes | No |

If `plain` has `compileJava`, check whether another plugin applied Java to `plain`; the demo custom plugin does not apply Java. If `app` lacks `run`, check whether the Application plugin was applied to the right project.

### 14.2. Dry-run shows the task graph, not task action behavior

~~~bash
./gradlew :app:run --dry-run
./gradlew :lib:test --dry-run
./gradlew :plain:coordinationReport --dry-run
~~~

`--dry-run` only builds the task plan without running Java `main`, JUnit tests, or `printReport()`. So do not expect `java=false,application=false` to appear in dry-run output.

To observe the effect callbacks had on task actions, run:

~~~bash
./gradlew -q :app:run --args="Linh"
./gradlew -q :plain:coordinationReport
~~~

### 14.3. Stacktraces and execution info

~~~bash
./gradlew :app:test --stacktrace
./gradlew :app:run --info
./gradlew -p build-logic test --stacktrace
~~~

Distinguish:

- **Configuration/plugin application failure:** error inside `CoordinationPlugin.apply`/listener.
- **Task provider error:** task `run` not yet registered or wrong task type.
- **Java compiler error:** Java source/toolchain/classpath issue.
- **JUnit runtime failure:** missing JUnit dependencies or conflicting test framework config.
- **TestKit failure:** plugin ID/descriptor/classpath or fixture script issue.
- **Configuration Cache failure:** task action reads mutable `Project`/build configuration state instead of typed inputs.

### 14.4. Configuration Cache

~~~bash
./gradlew :app:coordinationReport --configuration-cache
./gradlew :app:coordinationReport --configuration-cache
~~~

On the first run Gradle can store configuration state; on the second run it can reuse it if nothing changed and no incompatible build logic exists. `CoordinationReportTask` does not read `Project` inside `@TaskAction`, making it a clean pattern for configuration-cache-aware code.

Never guarantee a cache hit on every Gradle invocation: Gradle version, JDK, scripts, plugin builds, input changes, or task incompatibilities can invalidate the cache.

## 15. Troubleshooting — common pitfalls with withPlugin

| Symptom | Cause | Fix |
| --- | --- | --- |
| Java listener does not run | Java plugin was never applied to **that project** | Check plugin ID, project scope, and task list |
| Callback runs immediately even though registered "late" | Plugin was already applied earlier | That is the contract, not a bug |
| Callback never runs in `plain` | Java/Application absent | Expected for optional integration |
| `hasPlugin('java')` is false before Java applies | Snapshot checked too early | Use `withPlugin` |
| `Could not find method java()` | Extension does not exist yet or wrong DSL scope | Wait for Java and use typed `extensions.configure` |
| `Task with name run not found` | Missing Application plugin | Wait on `withPlugin('application')` |
| `UnknownPluginException` | Plugin ID/version fails to resolve | Check `pluginManagement`, included build, plugin ID |
| `Plugin with id ... not found` | Wrong plugin descriptor/classpath | Check `gradlePlugin` registration |
| `plain` project unexpectedly has `compileJava` | Another plugin forced Java | Trace the plugin application chain |
| Toolchain value varies with plugin order | Two policies set the same property | Define owner/convention/precedence |
| `Test.useJUnitPlatform` set yet tests fail | Missing JUnit engine/Launcher/runtime deps | Declare `testImplementation`/`testRuntimeOnly` |
| Wrong `withPlugin` callback type | Confusing `Plugin` with `AppliedPlugin` | Use the matching API callback |
| `tasks.named('run')` has wrong type | Vendor/other task is not `JavaExec` | Use accurate type, check task owner |
| Callback log disappears on Configuration Cache hit | Callback ran during configuration phase | Put observable output inside task actions |
| Cannot import plugin types | `build-logic` classpath lacks API | Declare dependency in proper scope |
| `NoClassDefFoundError` when vendor plugin is present | Vendor plugin ABI/runtime classpath mismatch | Test supported versions, avoid internal APIs |
| Plugin code reads `mainClass.get()` too early | Consumer has not set property yet | Lazy Provider/task configuration |
| `:build-logic:test` does not exist | `build-logic` is an included build | Use `./gradlew -p build-logic test` |
| TestKit cannot find plugin ID | Missing plugin-under-test classpath | `withPluginClasspath()` and plugin registration |
| `--dry-run` prints no report marker | Task action does not run during dry-run | Run the actual task |
| Task action fails Configuration Cache | Reads mutable `Project` state during execution | Typed `Property`/inputs/outputs |
| Java CLI outside Gradle lacks `mode=coordinated` | Only Gradle Application `run` sets the property | Pass `-Ddemo.mode` if running manually |
| Plugin tests only check "after" order, not "before" | Incomplete test coverage | Test before/after/absent |

## 16. Exercises and answers

### Exercise 1 — Does `withPlugin` automatically apply Java?

No. `withPlugin('java')` only registers a callback. Project `:plain` without the Java plugin does not automatically get `compileJava`.

### Exercise 2 — Custom plugin before Java Library?

`:lib` declares custom before `java-library`. The Java callback waits until Java is applied, then sets the report flag `true`. Result: `java=true,application=false`.

### Exercise 3 — Custom plugin after Application?

`:app` declares Application before custom. Both Java and Application are already applied, so callbacks run immediately. Result: `java=true,application=true`.

### Exercise 4 — What if `withPlugin` is replaced with a single `hasPlugin`?

Applying the plugin before Java will miss the configuration. A listener is needed to stay order-independent.

### Exercise 5 — When to use `apply`?

When the plugin mandates Java as part of its contract. When Java is only an optional capability, `withPlugin` is better.

### Exercise 6 — What object does the callback receive?

`withPlugin` receives `AppliedPlugin` metadata; `plugins.withId` receives the `Plugin` instance. To configure the Java extension, use `extensions.configure(JavaPluginExtension)`.

### Exercise 7 — Why use `configureEach`?

It configures `JavaCompile`/`Test` tasks lazily and also covers tasks registered later. `withPlugin` alone does not solve task realization.

### Exercise 8 — Why can the Application callback find the `run` task?

When `withPlugin('application')` runs, the Application plugin has already applied and registered its standard `run` task. Calling `tasks.named('run', JavaExec).configure` afterward is valid.

### Exercise 9 — How does manual `java` differ from `:app:run`?

`:app:run` receives `demo.mode=coordinated` set by the custom plugin. Running `java -cp ... demo.app.Main Linh` manually has no such property and prints `mode=absent`.

### Exercise 10 — When does the report appear?

`coordinationReport` is a task action; it prints only when the task executes. `--dry-run` skips task actions, so no marker appears.

### Exercise 11 — Does the Java callback automatically add JUnit?

No. `useJUnitPlatform()` selects the framework; consumers still need `testImplementation` and `testRuntimeOnly`.

### Exercise 12 — Which three cases must TestKit verify?

Custom plugin **before** Java, custom **after** Application, and custom **without** Java/Application. Add further tests to verify real toolchain/encoding/`run` behavior.

### Exercise 13 — Two plugins both setting the Java toolchain?

`withPlugin` only solves availability, not ownership. Define a clear policy owner, using `convention` for defaults or `set` for mandatory values.

### Exercise 14 — Is vendor ID presence enough to integrate a vendor task?

No. The type/class must be on the plugin classpath and binary-compatible across versions. Optional integration can use `compileOnly` for the vendor API with proper runtime/TestKit setup.

### Exercise 15 — Must the Java callback wait until after project evaluation?

No. The callback runs right after **plugin application**, which may precede user DSL lines below `plugins { }`. Never read final user configuration too early.

### Exercise 16 — Why does `plain` still have `coordinationReport`?

The custom plugin registers the task **unconditionally**. The two Java/Application listeners only flip task input flags when optional plugins appear.

## 17. Checklist for writing safe coordination plugins

1. Distinguished mandatory vs. optional capabilities?
2. For optional plugins, used `pluginManager.withPlugin` instead of early `hasPlugin` checks?
3. Callback works when the target plugin was applied **before**?
4. Callback works when the target plugin is applied **after**?
5. Callback does not run when the target plugin is **absent**, and that state is valid?
6. Listener registered on the right `Project.pluginManager`?
7. Plugin IDs accurately reflect the required capability (`java`/`application`/`java-library`)?
8. Callbacks configure the model only after plugin application, never assuming extensions/tasks exist beforehand?
9. Uses `tasks.register`, `tasks.named`, `configureEach`, and typed extensions?
10. Avoided `afterEvaluate` for waiting on plugins?
11. Avoided reading user `Property.get()` prematurely?
12. Defined ownership when multiple plugins set Java toolchain/encoding/test framework?
13. Avoided artificial task dependencies just to force log ordering?
14. External plugin APIs have proper dependency scopes/versions?
15. Avoided treating `withPlugin` as a plugin resolver or auto-apply mechanism?
16. Task actions use typed inputs/outputs compatible with Configuration Cache?
17. Gradle TestKit functional tests cover before/after/absent?
18. Java 17/JUnit/Gradle Wrapper versions match dev/CI?
19. `:app:run` and manual `java -cp` produce expected stdout matching the system property source?
20. Tested across the support matrix before releasing the plugin to multiple projects?

## 18. Official documentation

- [Gradle PluginManager API](https://docs.gradle.org/current/javadoc/org/gradle/api/plugins/PluginManager.html): `withPlugin`, `apply`, `hasPlugin`, `findPlugin`, `AppliedPlugin`.
- [Gradle PluginContainer API](https://docs.gradle.org/current/javadoc/org/gradle/api/plugins/PluginContainer.html): `withId` and `Plugin` callback.
- [Gradle General Best Practices](https://docs.gradle.org/current/userguide/best_practices_general.html): plugin-order independence and avoiding `afterEvaluate`.
- [Gradle Binary Plugins](https://docs.gradle.org/current/userguide/implementing_gradle_plugins_binary.html): `Plugin<Project>`, Gradle plugin development, external plugin integration.
- [Gradle Groovy Gradle Plugin](https://docs.gradle.org/current/userguide/groovy_gradle_plugin.html): configuring `groovy-gradle-plugin`.
- [Gradle TestKit](https://docs.gradle.org/current/userguide/test_kit.html): `GradleRunner`, `withPluginClasspath()`.
- [Gradle Testing Plugins](https://docs.gradle.org/current/userguide/testing_gradle_plugins.html): functional test patterns.
- [Gradle Task Configuration Avoidance](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html): `tasks.register`/`named`/`configureEach`.
- [Gradle Lazy Configuration](https://docs.gradle.org/current/userguide/lazy_configuration.html): `Property<T>`/`Provider<T>`/`convention`.
- [Gradle Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html): Java 17 toolchain.
- [Gradle Java Testing](https://docs.gradle.org/current/userguide/java_testing.html): `Test.useJUnitPlatform` and JUnit runtime.
- [Gradle Application Plugin](https://docs.gradle.org/current/userguide/application_plugin.html): `run`/`JavaExec`.
- [Gradle Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): configuration and task execution restrictions.
