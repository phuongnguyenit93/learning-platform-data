# Plugin Interaction and When to Use `withPlugin` in Gradle

## 1. The Problem: Plugins Can Be Applied Before or After Your Build Logic

In Gradle, a plugin is the unit that extends a build: the Java plugin creates the `java` extension and tasks such as `compileJava`/`test`; the Application plugin creates the `application` extension and `run`; the Maven Publish plugin creates the publishing model. A piece of build logic or a convention plugin that wants to configure them depends on **when those elements appear**.

This code easily fails if it runs before the Java plugin has been applied:

~~~groovy
tasks.named('compileJava') {
    options.encoding = 'UTF-8'
}
~~~

`tasks.named` can only look up **already registered** tasks. If the Java plugin has not registered `compileJava` yet, the lookup can throw an error. When building a convention plugin, you often do not control whether users place the Java plugin before or after your plugin.

That is why Gradle provides the API:

~~~groovy
pluginManager.withPlugin('java') {
    tasks.named('compileJava') {
        options.encoding = 'UTF-8'
    }
}
~~~

**`withPlugin` means: "Once a plugin with this ID has been applied, run my integration block."** It does not mean "apply the plugin automatically", "wait for every project to finish configuring", or "run code every time a task executes".

After this lesson, you will be able to:
- Distinguish plugin resolution, plugin application, project configuration, and task execution.
- Predict accurately when a `withPlugin` callback runs in three scenarios: plugin already applied, applied later, and never applied.
- Distinguish `pluginManager.apply`, `withPlugin`, `hasPlugin`, `findPlugin`, and `plugins.withId`.
- Use `tasks.named`/`tasks.withType(...).configureEach` to configure plugin-created tasks while remaining lazy.
- Coordinate multiple plugins in a way that depends minimally on plugin ordering.
- Try a timing example with deterministic stdout, a runnable Java 17 Application, and a binary plugin using `buildSrc`.
- Avoid pitfalls with `afterEvaluate`, the configuration cache, callback scope, and the plugin API classpath.

Examples use **Gradle Groovy DSL** (`build.gradle`/`settings.gradle`), the Gradle Wrapper, and JDK 17+ for Java sections. Linux/macOS: `./gradlew`; Windows PowerShell: `.\gradlew.bat`.

## 2. Understanding Build Phases Properly

A Gradle project can go through:

~~~text
plugins {} / pluginManager.apply(...)
          |
          v
Resolve plugin (if external plugin)
          |
          v
Apply plugin to target Project
  - create extensions
  - register configurations/tasks
  - possibly apply other plugins
          |
          v
Plugin applied
          |
          +----> pending withPlugin(id) callbacks
          |
          v
Build scripts and other plugins keep configuring the project
          |
          v
Task graph -> task execution
~~~

**Key point:** `withPlugin` runs **after the plugin is applied**, yet potentially **before the user sets final configuration values** later in the script. This callback belongs to the **configuration phase**, not a task action.

### 2.1. `plugins {}` Differs from `pluginManager.apply` in Placement

Project scripts usually have:

~~~groovy
plugins {
    id 'java'
}

pluginManager.withPlugin('java') {
    println 'Java plugin is present'
}
~~~

Gradle processes the `plugins {}` block early, before the script body. Thus, by the time the body reaches `withPlugin`, the Java plugin is already applied and the callback runs **immediately**.

To illustrate a callback registered before the plugin appears, you can use:

~~~groovy
pluginManager.withPlugin('java') {
    println 'Java now applied'
}

pluginManager.apply('java')
~~~

Using `pluginManager.apply('java')` in a build script is valid for core plugins. For external plugins, it does not automatically choose a version or download the plugin unless an appropriate plugin classpath/resolution is already configured.

### 2.2. Do Not Confuse "Plugin Applied" with "Task Executed"

~~~groovy
pluginManager.withPlugin('java') {
    println 'config callback'
}

tasks.register('sayHello') {
    doLast {
        println 'task action'
    }
}
~~~

- `config callback` can appear when running `./gradlew help`, as long as the Java plugin is applied.
- `task action` only appears when `sayHello` is executed.
- If the configuration cache is reused, the script/callback may not run again, whereas the task action can still run if the task is requested and not skipped.

Do not write artifacts, make network calls, or mutate databases directly inside a `withPlugin` callback just because you want to "do something once Java is present". Side effects required per build belong in tasks with input/output contracts or dedicated lifecycle tools.

## 3. Exact Semantics of `PluginManager.withPlugin`

Official Java API:

~~~java
void withPlugin(String id, Action<? super AppliedPlugin> action);
~~~

Groovy DSL:

~~~groovy
pluginManager.withPlugin('java') { appliedPlugin ->
    println appliedPlugin.id
}
~~~

`AppliedPlugin` holds information about the applied plugin, such as the plugin ID. It is not `JavaPluginExtension` or the JavaPlugin instance.

If you do not need the parameter, write:

~~~groovy
pluginManager.withPlugin('java') {
    // Can configure Java extensions/tasks here.
}
~~~

### 3.1. Three Scenarios

| When registering `withPlugin` | What does Gradle do? |
| --- | --- |
| Plugin ID is already applied to the same project | **Invokes callback immediately** |
| Plugin is not yet applied, but applied later | **Invokes callback immediately after the plugin is applied** |
| Plugin is never applied to the project | **Never invokes callback** |

You do not need to manually check `hasPlugin` and then register a separate listener for later application: `withPlugin` handles both timings.

### 3.2. Callbacks Do Not Apply Plugins

The snippet below does not create Java tasks:

~~~groovy
pluginManager.withPlugin('java') {
    println 'Only if Java is applied'
}
~~~

To make Java **mandatory**:

~~~groovy
pluginManager.apply('java')
~~~

Or in a project script:

~~~groovy
plugins {
    id 'java'
}
~~~

A custom plugin offering **optional integration** with Java should use `withPlugin`; a plugin that **requires Java to work** can actively call `pluginManager.apply('java')` inside `Plugin.apply`.

### 3.3. How Many Times Is a Callback Called?

An action registered for a plugin ID is invoked when that plugin is applied. Gradle does not re-apply the same plugin ID multiple times to create multiple instances just because `apply` appears twice. However, if **you register multiple distinct callbacks**, all of them can run. Do not register the same task name from multiple callbacks expecting them to merge automatically.

### 3.4. Core Plugin IDs and External Plugin IDs

- Core: `java`, `application`, `java-library`, `maven-publish`, `war`...
- External: full ID supplied by the publisher, e.g., `com.example.conventions`.

`withPlugin` relies on the **plugin ID**, not on the JAR filename, Maven coordinates, source sets, or Java implementation class name. If the wrong plugin ID is given, the callback will not run even if a similarly named class is on the classpath.

## 4. Distinguishing `withPlugin`, `withId`, `hasPlugin`, `apply`

| API | Effect | Reacts to later apply? | Applies plugin itself? |
| --- | --- | --- | --- |
| `pluginManager.withPlugin('java') { ... }` | Callback when plugin ID is applied | Yes | No |
| `plugins.withId('java') { plugin -> ... }` | Callback by ID in PluginContainer | Yes | No |
| `pluginManager.hasPlugin('java')` | Boolean **current** status | No | No |
| `pluginManager.findPlugin('java')` | Current `AppliedPlugin` or null | No | No |
| `pluginManager.apply('java')` | Ensures plugin is applied | Not a callback | Yes |
| `plugins.apply('java')` | Applies plugin via PluginContainer | Not a callback | Yes |
| `plugins.configureEach { plugin -> ... }` | Observes/configures plugin instances | Collection-based | No |
| `afterEvaluate { ... }` | Callback after project evaluation finishes | Does not directly wait on plugins | No |

### 4.1. `plugins.withId` Takes a Different Parameter

~~~groovy
pluginManager.withPlugin('java') { applied ->
    println 'Applied ID=' + applied.id
}

plugins.withId('java') { pluginInstance ->
    println 'Instance=' + pluginInstance.class.simpleName
}
~~~

`PluginManager.withPlugin` receives **`AppliedPlugin`**, whereas `PluginContainer.withId` receives the **plugin instance**. Both support plugins already applied as well as plugins applied in the future. For ID-based integration, Gradle recommends `pluginManager.withPlugin`; if you need to filter by **plugin class**, you can use `plugins.configureEach` combined with `instanceof` when appropriate.

### 4.2. `hasPlugin` Is Only a Snapshot

Unreliable example if the custom plugin is applied before Java:

~~~groovy
if (pluginManager.hasPlugin('java')) {
    tasks.named('compileJava') {
        options.encoding = 'UTF-8'
    }
}
~~~

At this point Java is not yet applied, so the condition is false. When Java is applied later, **no callback was registered**, so the integration never takes effect.

Replace with:

~~~groovy
pluginManager.withPlugin('java') {
    tasks.named('compileJava') {
        options.encoding = 'UTF-8'
    }
}
~~~

`hasPlugin` is still useful when you genuinely need an answer **right now**, such as for a diagnostic message. It cannot replace a listener when plugin order is not fixed.

### 4.3. Why Not Use `afterEvaluate` Instead?

~~~groovy
afterEvaluate {
    if (pluginManager.hasPlugin('java')) {
        tasks.named('compileJava') {
            options.encoding = 'UTF-8'
        }
    }
}
~~~

`afterEvaluate` observes **project evaluation**, not directly whether a plugin has been applied. When multiple plugins/callbacks configure a project, the ordering of `afterEvaluate` blocks easily becomes confusing; combining it with lazy task registration can also trigger configuration too late. Gradle recommends:
- `withPlugin` for **plugin application**.
- `Provider`/`Property` and `convention(...)` for **lazy configuration values**.
- `tasks.named`/`configureEach` for **task registration/configuration avoidance**.

There is no reason to use `afterEvaluate` solely because "a plugin might appear later".

## 5. Runnable Demo A: Exact Callback Order

This exercise needs no Java source code or Maven Central. Create a Gradle project with:

**`settings.gradle`:**

~~~groovy
rootProject.name = 'hook-timing-lab'
~~~

**`build.gradle` — complete:**

~~~groovy
println '01 register early hook'

pluginManager.withPlugin('java') {
    println '03 Java early hook fired'
}

println '02 before apply'
pluginManager.apply('java')
println '04 after apply'

pluginManager.withPlugin('java') {
    println '05 Java late hook fired immediately'
}

pluginManager.withPlugin('war') {
    println 'This should not print without war'
}

tasks.register('showOrder') {
    group = 'help'
    doLast {
        println '06 task action'
    }
}
~~~

Run:

~~~bash
./gradlew showOrder --quiet --no-configuration-cache
~~~

**Stdout of the `println` calls written in the script/task:**

~~~text
01 register early hook
02 before apply
03 Java early hook fired
04 after apply
05 Java late hook fired immediately
06 task action
~~~

Explanation:
1. The Java hook is registered, but Java is not applied yet so it **does not run yet**.
2. Line `02` prints before `pluginManager.apply('java')`.
3. Gradle applies the Java plugin, then runs the waiting Java callback.
4. `apply` returns, and line `04` prints.
5. The late Java callback is registered after Java was applied, so it runs **immediately** and prints `05`.
6. `showOrder` is executed by Gradle after configuration, printing `06`.
7. The War plugin is never applied, so the `war` callback never runs.

We use `--no-configuration-cache` to **observe configuration-time prints again** on each run. If the configuration cache is reused, Gradle may skip re-evaluating the script and configuration-time lines will not appear, even though the task still runs properly.

### 5.1. If Java Is Applied via `plugins {}` Before the Callback

Replace `build.gradle` with:

~~~groovy
plugins {
    id 'java'
}

println 'before callback registration'

pluginManager.withPlugin('java') {
    println 'Java already applied -> immediate'
}

println 'after callback registration'
~~~

Run:

~~~bash
./gradlew help --quiet --no-configuration-cache
~~~

**Order of lines printed by the build script:**

~~~text
before callback registration
Java already applied -> immediate
after callback registration
~~~

The `help` task may print its own help text depending on the Gradle version; the three lines above are the markers emitted by the script, not the entirety of Gradle's stdout.

### 5.2. If the Plugin Is Never Applied

~~~groovy
pluginManager.withPlugin('java') {
    println 'Java callback'
}

tasks.register('plain') {
    doLast { println 'Plain task works' }
}
~~~

Run `./gradlew plain --quiet`; output printed by the task:

~~~text
Plain task works
~~~

There is no `Java callback`. `withPlugin` does not force Java to be applied. This is the correct behavior of an **optional integration**.

## 6. Combining with Task Configuration Avoidance

By itself, `withPlugin` only tells you **when a plugin is ready**. To configure tasks safely and efficiently, you also need lazy task APIs:

| API | Meaning |
| --- | --- |
| `tasks.register('name', Type)` | Registers a task and returns a `TaskProvider` without creating the instance immediately |
| `tasks.named('name', Type) { ... }` | Configures an already-registered task by name, lazily |
| `tasks.withType(Type).configureEach { ... }` | Configures every task of that type when realized, including tasks registered later |
| `tasks.getByName('name')` | Looks up/realizes a task immediately; avoid when unnecessary |
| `tasks.create('name')` | Eagerly creates a task; prefer `register` |
| `tasks.withType(Type).all { ... }` | Can eagerly configure tasks; prefer `configureEach` |

### 6.1. A Specific Task After Plugin Application

~~~groovy
pluginManager.withPlugin('java') {
    tasks.named('compileJava', JavaCompile) {
        options.encoding = 'UTF-8'
    }
}
~~~

`compileJava` is registered by the Java plugin. The hook guarantees Java is applied before looking up the task name. `tasks.named` still avoids forcing the task to be realized/executed immediately. Note that `JavaCompile` is a Gradle API class, which can be imported via `org.gradle.api.tasks.compile.JavaCompile` when writing separate build logic files.

### 6.2. All Java Compile Tasks, Including Those Registered Later

~~~groovy
pluginManager.withPlugin('java') {
    tasks.withType(JavaCompile).configureEach {
        options.encoding = 'UTF-8'
    }
}
~~~

If another plugin later creates `compileIntegrationJava` or `compileTestJava`, the `configureEach` callback still applies to tasks of type `JavaCompile` in the same project when they are configured.

**Two distinct callback layers:**
- `withPlugin` waits for **plugin application**.
- `configureEach` waits for **task realization/configuration**.

Just because a plugin is applied **does not mean** all of its tasks have already been created/realized. Hence, do not call `tasks.getByName(...)` to force every task into existence.

### 6.3. Warning About Configuring Another Task Inside a Task Configuration Closure

Do not write logic like:

~~~groovy
tasks.register('alpha') {
    tasks.named('beta') {
        // intentionally configuring another task from inside alpha's configuration closure
    }
}
~~~

This creates an order dependency on when `alpha` is realized. When a build only requests `beta`, `alpha`'s configuration code may never run, making behavior unstable. Register task providers and task relationships at the appropriate plugin/script configuration level, rather than relying on another task's closure to produce side effects.

## 7. Runnable Demo B: Java 17 Application and Two Plugin Hooks

This example includes a **real runnable Java application** without third-party libraries or plugins. It shows the Application plugin applying the Java plugin indirectly and `withPlugin` still working when hooks are registered before apply.

### 7.1. Structure

~~~text
plugin-interaction-lab/
├── settings.gradle
├── build.gradle
├── src/main/java/demo/Main.java
├── gradlew
├── gradlew.bat
└── gradle/wrapper/
    ├── gradle-wrapper.jar
    └── gradle-wrapper.properties
~~~

The machine needs a Gradle Wrapper compatible with JDK 17 and a Java 17 toolchain. If no Wrapper exists yet, use an installed Gradle to run `gradle wrapper` once and commit the Wrapper files to the repository.

**`settings.gradle`:**

~~~groovy
rootProject.name = 'plugin-interaction-lab'
~~~

### 7.2. `build.gradle` — complete

~~~groovy
import org.gradle.api.plugins.JavaApplication
import org.gradle.api.plugins.JavaPluginExtension
import org.gradle.api.tasks.compile.JavaCompile
import org.gradle.api.tasks.testing.Test
import org.gradle.jvm.toolchain.JavaLanguageVersion

pluginManager.withPlugin('java') {
    extensions.configure(JavaPluginExtension) { javaExt ->
        javaExt.toolchain.languageVersion.convention(
            JavaLanguageVersion.of(17)
        )
    }

    tasks.withType(JavaCompile).configureEach {
        options.encoding = 'UTF-8'
    }

    tasks.withType(Test).configureEach {
        systemProperty 'lab.profile', 'demo'
    }
}

pluginManager.withPlugin('application') {
    extensions.configure(JavaApplication) { appExt ->
        appExt.mainClass.set('demo.Main')
    }
}

// Apply Application after registering both callbacks.
// Application also applies Java and Distribution plugins.
pluginManager.apply('application')

pluginManager.withPlugin('java') {
    tasks.named('compileJava', JavaCompile) {
        options.compilerArgs.add('-Xlint:deprecation')
    }
}
~~~

**Timeline:**
1. `java` callback is registered, does not run yet.
2. `application` callback is registered, does not run yet.
3. `pluginManager.apply('application')` applies the Application plugin, while the Java plugin is also applied by Application's mechanism.
4. The `java` hook runs once Java is applied: configures `JavaPluginExtension`, plus `JavaCompile`/`Test` via `configureEach`.
5. The `application` hook runs once Application is applied: sets `mainClass` on the `JavaApplication` extension.
6. The final `java` hook runs immediately since Java is already present, configuring `compileJava` via `tasks.named`.
7. Java sources compile only when required tasks execute; `withPlugin` never runs `compileJava` or `run` by itself.

`JavaPluginExtension` is the Java plugin's API, whereas `JavaApplication` is the extension added by the Application plugin; they are not the same object. `convention(JavaLanguageVersion.of(17))` sets a default, so users can still configure `java.toolchain.languageVersion.set(...)` afterward.

### 7.3. `src/main/java/demo/Main.java`

~~~java
package demo;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println("withPlugin OK: Java + Application");
    }
}
~~~

Package name, directory, and public class match. The Java code needs no external dependencies.

### 7.4. Running

~~~bash
./gradlew tasks --all
./gradlew run --quiet
~~~

**Exact stdout from `Main.main` (excluding environment logs):**

~~~text
withPlugin OK: Java + Application
~~~

The Application plugin creates the `run` task of type `JavaExec`. `tasks.withType(Test).configureEach` only changes system properties of `Test` tasks; it **does not** change JVM properties of `run`. If you want to configure `run`, do so inside the Application hook:

~~~groovy
pluginManager.withPlugin('application') {
    tasks.named('run', JavaExec) {
        systemProperty 'lab.profile', 'run'
    }
}
~~~

This is an **optional snippet** for projects that already have the Application plugin. `JavaExec` must be imported or resolved via Gradle DSL defaults. In the main demo, the app does not read any system property so stdout remains unchanged.

## 8. Demo C: Writing a Custom Plugin in Java Inside `buildSrc`

The goal is to create a plugin with **optional integration** with Java: whether a project applies the custom plugin before or after the Application/Java plugin, it receives the same configuration. This is a realistic use case for `withPlugin`.

### 8.1. Structure

~~~text
custom-plugin-lab/
├── settings.gradle
├── build.gradle
├── src/main/java/demo/Main.java
├── buildSrc/
│   ├── build.gradle
│   └── src/main/java/demo/build/OptionalJavaPlugin.java
├── gradlew
├── gradlew.bat
└── gradle/wrapper/
    ├── gradle-wrapper.jar
    └── gradle-wrapper.properties
~~~

**`settings.gradle`:**

~~~groovy
rootProject.name = 'custom-plugin-lab'
~~~

**`buildSrc/build.gradle`:**

~~~groovy
plugins {
    id 'java-gradle-plugin'
}

gradlePlugin {
    plugins {
        optionalJava {
            id = 'demo.optional-java'
            implementationClass = 'demo.build.OptionalJavaPlugin'
        }
    }
}
~~~

`java-gradle-plugin` registers the plugin ID and implementation class. Gradle generates the required metadata descriptor automatically; you do not need to manually write `META-INF/gradle-plugins/*.properties` when using the DSL above.

### 8.2. `buildSrc/src/main/java/demo/build/OptionalJavaPlugin.java`

~~~java
package demo.build;

import org.gradle.api.Plugin;
import org.gradle.api.Project;
import org.gradle.api.plugins.JavaPluginExtension;
import org.gradle.api.tasks.compile.JavaCompile;
import org.gradle.jvm.toolchain.JavaLanguageVersion;

public final class OptionalJavaPlugin implements Plugin<Project> {
    @Override
    public void apply(Project project) {
        project.getPluginManager().withPlugin("java", applied -> {
            project.getExtensions().configure(
                JavaPluginExtension.class,
                extension -> extension.getToolchain()
                    .getLanguageVersion()
                    .convention(JavaLanguageVersion.of(17))
            );

            project.getTasks().withType(JavaCompile.class)
                .configureEach(task ->
                    task.getOptions().setEncoding("UTF-8")
                );
        });
    }
}
~~~

Analysis:
- `Plugin<Project>` indicates the plugin applies to a Project, with method `apply(Project project)`.
- `withPlugin("java", ...)` registers the callback on that exact project.
- The plugin **does not apply Java itself**, so it can be applied to a non-Java project without adding compile tasks.
- When Java appears, the Java extension and task types exist to configure.
- `configureEach` applies encoding to `JavaCompile` tasks even if they are registered later.
- The plugin's Java source is **build logic**, compiled by `buildSrc` and placed on the main build's classpath; it is not a Java application run via `java demo.build.OptionalJavaPlugin`.

### 8.3. Consumer Build Script, Order A

**Root `build.gradle`:**

~~~groovy
plugins {
    id 'demo.optional-java'
    id 'application'
}

application {
    mainClass = 'demo.Main'
}
~~~

**`src/main/java/demo/Main.java`:**

~~~java
package demo;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println("Order independent plugin");
    }
}
~~~

Run:

~~~bash
./gradlew run --quiet
~~~

**Java program stdout:**

~~~text
Order independent plugin
~~~

In this order, the custom plugin applies first; it registers the hook. The Application plugin applies next and implicitly applies Java; the hook fires.

### 8.4. Consumer Build Script, Order B

Swap the two lines inside the `plugins` block:

~~~groovy
plugins {
    id 'application'
    id 'demo.optional-java'
}
~~~

Keep the `application` block and Java file unchanged. `./gradlew run --quiet` still outputs:

~~~text
Order independent plugin
~~~

In order B, Java is already applied before the custom plugin runs, because Application applies Java. The `withPlugin("java")` callback runs **immediately when the custom plugin registers it**. That is why it is order-independent.

### 8.5. When Java Must Be Applied Mandatorily

If a company defines a convention plugin **exclusively for Java projects**, state the contract clearly and apply Java directly:

~~~java
@Override
public void apply(Project project) {
    project.getPluginManager().apply("java");
    // From here on, the Java extension and compile task model are ready.
}
~~~

This is a **snippet**, not a full new class. Design distinction:
- Plugin with **optional integration**: `withPlugin`, does not alter project semantics if Java is absent.
- Plugin with **mandatory requirement**: `apply`, guarantees the project has Java capability.

Do not use `withPlugin` and wait indefinitely if a plugin genuinely cannot function without Java and should fail fast with a clear error.

## 9. Integrating Only When Both Plugins Are Present

Suppose you want to create a Maven publication when **both Java Library and Maven Publish** are applied. You do not know the order, so register nested callbacks:

~~~groovy
pluginManager.withPlugin('java-library') {
    pluginManager.withPlugin('maven-publish') {
        // Both plugins applied: Java component and publishing extension exist.
    }
}
~~~

Sequence:
- If Java Library arrives first: the outer callback runs, registering the callback for Maven Publish.
- If Maven Publish arrives first: when Java Library arrives later, the outer callback runs and then the inner callback runs **immediately**.
- If only one plugin is present: the integration block does not run.

An illustrative **snippet** configuring a publication, without an upload repository:

~~~groovy
import org.gradle.api.publish.maven.MavenPublication

pluginManager.withPlugin('java-library') {
    pluginManager.withPlugin('maven-publish') {
        publishing {
            publications {
                create('library', MavenPublication) {
                    from components.java
                }
            }
        }
    }
}
~~~

When a project has:

~~~groovy
plugins {
    id 'java-library'
    id 'maven-publish'
}
~~~

both plugins are applied, and the integration creates a publication named `library` from the Java component. No `publish` action is invoked here, and the snippet does not upload artifacts over the network. If another plugin already created a publication named `library`, `create` may error; convention plugin authors must agree on who owns publications.

**Subtlety:** `withPlugin` only provides **plugin order independence**. It does not automatically resolve cases where two plugins both call `set` on the same property, create tasks with the same name, or introduce conflicting configuration. Those issues require policy, clear ownership, `Property.convention`, and integration tests.

## 10. Callback Runs After Plugin Apply, Not Necessarily After Final User Configuration

An anti-pattern:

~~~groovy
pluginManager.withPlugin('java') {
    def toolchainNow = java.toolchain.languageVersion.get()
    println toolchainNow
}
~~~

The Java extension may exist while the toolchain language version has no value yet, or the user still intends to set it on lines further down. `withPlugin` runs after **plugin application**, not after all scripts/plugins have finished configuring.

**Prefer Provider/Property:**

~~~groovy
pluginManager.withPlugin('java') {
    extensions.configure(JavaPluginExtension) {
        toolchain.languageVersion.convention(JavaLanguageVersion.of(17))
    }
}
~~~

`convention` sets a **default** that users can override with `set`. If business requirements must enforce a specific JDK/version, design explicit policy/validation instead of reading early and assuming the value is already final.

Similarly:
- Do not force `get()` on every task inside a callback just to read its status.
- Do not resolve `compileClasspath` arbitrarily inside a configuration callback.
- Do not capture a snapshot of a user-supplied environment value if task outputs need dependency tracking; wire Providers into task properties.

## 11. Multi-Project Builds and Callback Scope

Each Gradle project has its own plugin manager:

~~~text
root
├── app    (application)
└── lib    (java-library)
~~~

If root `build.gradle` has:

~~~groovy
pluginManager.withPlugin('java') {
    println 'Root Java plugin detected'
}
~~~

that callback **only observes plugins applied to the root project**; it does not automatically fire when `:app` or `:lib` applies Java.

You can write callbacks from root for subprojects:

~~~groovy
subprojects {
    pluginManager.withPlugin('java') {
        tasks.withType(JavaCompile).configureEach {
            options.encoding = 'UTF-8'
        }
    }
}
~~~

This is an example of **cross-project configuration**. It can work, though in large builds you should prefer **convention plugins applied directly to each subproject** to avoid configuration-time coupling across projects, support isolated projects, and improve reusability.

### 11.1. Indirectly Applied Plugins

- The Application plugin **applies the Java plugin**.
- The Java Library plugin also builds on top of the Java plugin.
- A convention plugin may apply Java via `project.pluginManager.apply('java')`.

Hence `withPlugin('java')` can run even if the project did not directly write `plugins { id 'java' }`. If logic is meant exclusively for library publication/API, you may need to listen for **`java-library`** rather than just `java`.

### 11.2. Do Not Over-Infer

The `withPlugin('java')` hook only indicates that the Java plugin has been applied to the target. It **does not** prove that:
- Java source code exists or compiles cleanly.
- JUnit Platform is configured.
- A Maven publication was created.
- A Java toolchain has been downloaded/installed.
- The user has finished setting all DSL values.
- All other plugin callbacks have finished running.

It is a **plugin readiness signal**, not an end-to-end build verification.

## 12. Configuration Cache and Side Effects

`withPlugin` is **configuration logic**. When Gradle uses the configuration cache, it can reuse the configuration model without re-evaluating the build script, so callbacks/`println` inside them will not run on every invocation. Do not treat it as an action guaranteed to run on every invocation.

**Avoid:**

~~~groovy
pluginManager.withPlugin('java') {
    new File('/tmp/gradle-info.txt').text = 'Java plugin active'
}
~~~

This code writes a file **directly during configuration**, hardcodes a machine-specific path, and declares no task outputs.

**Proper approach:** only **register a task** inside the callback:

~~~groovy
pluginManager.withPlugin('java') {
    def report = layout.buildDirectory.file('reports/java-hook.txt')

    tasks.register('writeJavaHookReport') {
        outputs.file(report)

        doLast {
            def target = report.get().asFile
            target.parentFile.mkdirs()
            target.setText('Java plugin active\n', 'UTF-8')
        }
    }
}
~~~

This snippet illustrates separating registration from execution. In production convention plugins, use a **typed custom task** with `RegularFileProperty`, `@OutputFile`/`@TaskAction`, and avoid capturing `Project`/build script objects incompatible with the configuration cache inside the task action.

### 12.1. Performance Checklist

- Prefer `tasks.register`, not `tasks.create`.
- Prefer `tasks.named`, not `tasks.getByName` when the instance is not needed immediately.
- Prefer `tasks.withType(...).configureEach`, not `all`.
- Use `Property/Provider` to keep values lazy.
- Do not resolve all configurations or iterate over every task inside `withPlugin`.
- Never make network calls, write sources/artifacts, or publish/deploy inside configuration callbacks.
- Test with `--configuration-cache` when building reusable plugins.

### 12.2. External Plugin Classpath

If a custom plugin uses the API of an external plugin in its code:
- The plugin API must be present on the **compile classpath** when building the custom plugin.
- At runtime, the plugin API/classes may differ in version depending on what the consumer applied.
- Gradle documents using `compileOnly` for an optional plugin's API to avoid leaking unnecessary plugin classpath dependencies to consumers.
- Use `withPlugin('external.plugin.id')` so integration code only runs when that plugin is present.

**`withPlugin` does not download plugins**; it does not determine plugin versions, repository URLs, or credentials. If a consumer cannot resolve a plugin, fix plugin resolution settings or build-logic dependencies.

## 13. Common Errors and How to Diagnose Them

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `UnknownTaskException` on `tasks.named('compileJava')` | Java had not registered the task yet during lookup | Wrap inside `withPlugin('java')` |
| `withPlugin('java')` never runs | The Java plugin is not actually applied to that project | Check ID/target/plugin application; if mandatory, apply it |
| Hook runs immediately even at the end of the script | Java was already applied by `plugins {}` before the script body | Expected behavior |
| Hook stops printing on subsequent runs with config cache | The configuration model was reused | Do not use configuration logging as proof of task execution |
| `hasPlugin('java')` returns false and misses Java | Snapshot taken too early | Use `withPlugin` |
| `withPlugin` sets property, yet user overrides it later | The hook is not a project-final callback | Use `convention`/Provider or controlled validation policy |
| Root hook fails to react to Java in `:lib` | Plugin manager is scoped per project | Apply a convention plugin in `:lib` |
| Configuring too many `JavaCompile` tasks eagerly | Used eager `all`/`getByName` | Switch to `configureEach`/`named` |
| `NoClassDefFoundError` with an external plugin | Incompatible implementation API classpath or missing plugin runtime | Check plugin dependency/version and optional integration guards |
| Two callbacks create a task with the same name | Overlapping ownership responsibility | Only one plugin registers the task; the other configures via provider |
| `afterEvaluate` makes results order-dependent | Fragile project callback ordering | `withPlugin` + lazy APIs |
| Java hook runs when applying Application | Application applies Java | Expected behavior |
| Java hook fails to configure extension | Wrong extension type or different plugin ID applied | Use `JavaPluginExtension` after Java applies |
| Nested hook never runs | One of the two plugins is not applied | Check both plugin IDs |
| Side effects in hook produce unexpected artifacts | Writing during configuration phase | Create a task with declared outputs instead of writing inside the hook |

### 13.1. Investigation Commands

~~~bash
./gradlew help --no-configuration-cache
./gradlew tasks --all
./gradlew showOrder --quiet --no-configuration-cache
./gradlew run --quiet
./gradlew compileJava --info
./gradlew help --configuration-cache
./gradlew help --configuration-cache
~~~

`showOrder`/`run`/`compileJava` only exist if the project defines those configurations. When inspecting `--info`, distinguish plugin application/configuration logs from task graph/execution logs. Never post logs publicly if they contain internal repository URLs/credentials.

### 13.2. Logic Inspection Procedure

1. Identify which Project/Settings/Gradle target the callback belongs to; this topic focuses mainly on `Project.pluginManager`.
2. Find the **exact plugin ID** applied to the project.
3. Determine whether it is applied directly, in `plugins {}`, or indirectly by another plugin.
4. Compare when the callback is registered versus when apply happens.
5. Verify the exact tasks/extensions contributed by the plugin.
6. Check for eager task lookups, `Provider.get`, or `afterEvaluate`.
7. Check whether user configuration after the plugin callback overrides defaults.
8. Test both plugin orders in the same project and inspect the task graph/outputs.
9. Test the configuration cache and read the report if incompatible.
10. For reusable binary plugins, write TestKit/integration tests covering both plugin-present and plugin-absent cases.

## 14. Exercises with Answers

### Exercise 1 — Already Applied

~~~groovy
plugins {
    id 'java'
}
pluginManager.withPlugin('java') {
    println 'ready'
}
~~~

**Answer:** `ready` prints when the callback is **registered** during configuration, because `plugins {}` already applied Java before the script body; no `build` run is needed.

### Exercise 2 — Applied Later

~~~groovy
pluginManager.withPlugin('java') { println 'hook' }
println 'before'
pluginManager.apply('java')
println 'after'
~~~

**Answer:** Script output prints in the order `before`, `hook`, `after`. The hook runs right after Java is applied and before `apply` returns.

### Exercise 3 — Never Applied

A project only applies the Base plugin and has a `withPlugin('java')` callback. Do Java tasks appear automatically?

**Answer:** No. `withPlugin` does not apply plugins; the callback does not run when Java is absent.

### Exercise 4 — Badly Timed Snapshot

A convention plugin uses `if (pluginManager.hasPlugin('java')) { ... }`, and then the user applies Java. Does the integration logic re-run automatically?

**Answer:** No. `hasPlugin` only returns current state and registers no listener. Use `withPlugin`.

### Exercise 5 — Lazy Tasks

How does `tasks.withType(JavaCompile).configureEach` differ from `tasks.withType(JavaCompile).all`?

**Answer:** `configureEach` defers configuration until tasks need to be realized, avoiding eager configuration and applying to tasks added later.

### Exercise 6 — Not Yet the Final Value

`withPlugin('java')` reads `java.toolchain.languageVersion.get()` immediately, and then the user sets the toolchain afterward. Is the value read by the callback guaranteed to be final?

**Answer:** No; the callback only waits for Java to be applied. Use `Property.convention`/Provider instead of an early snapshot.

### Exercise 7 — Two Plugins

`withPlugin('java-library')` nests `withPlugin('maven-publish')`, and Maven Publish is applied first. Does the combined callback run when Java Library appears later?

**Answer:** Yes, because the inner callback is registered when Maven Publish is already applied, so it fires immediately.

### Exercise 8 — Indirectly Applied Plugin

A user applies `application` without declaring `java` directly. Does the `withPlugin('java')` callback run?

**Answer:** Yes. The Application plugin applies the Java plugin.

### Exercise 9 — PluginContainer

How do `plugins.withId('java') { plugin -> ... }` and `pluginManager.withPlugin('java') { applied -> ... }` differ in their parameter?

**Answer:** `withId` receives the **Plugin instance**; `withPlugin` receives **`AppliedPlugin`** metadata.

### Exercise 10 — `buildSrc`

The custom plugin in the Section 8 lab is applied **before** Application and then the order is swapped. Why do both produce the same output?

**Answer:** The `withPlugin("java")` callback handles both Java appearing later and Java already being applied. The integration is independent of order in `plugins {}`.

### Exercise 11 — Multi-Project

Does root `withPlugin('java')` automatically observe `:lib` applying `java-library`?

**Answer:** No. `PluginManager` is scoped per Project target; apply a convention plugin to each subproject that needs that behavior.

### Exercise 12 — Configuration Cache

Why might the `println` markers in the timing demo disappear on the next run when configuration cache is enabled?

**Answer:** Configuration state is reused, so Gradle does not need to re-evaluate the script and invoke callbacks again. Task actions still operate according to the task graph/up-to-date rules.

**Completion criteria:** You can predict when a plugin is applied, when hooks are registered and triggered, why `tasks.named` is valid inside a hook, when `apply` must be used instead of `withPlugin`, how to avoid eager tasks, and how to keep integrations working when plugin order is reversed.

## 15. Checklist for Build Authors

- [ ] Is the other plugin **mandatory**? If so, call `pluginManager.apply` explicitly.
- [ ] Is the other plugin **optional**? Use `pluginManager.withPlugin('exact.id')`.
- [ ] Do not use a `hasPlugin` snapshot as a future listener.
- [ ] Do not confuse plugin applied with project fully configured.
- [ ] Use `tasks.named` for existing tasks and `withType(...).configureEach` for all tasks of a type.
- [ ] Use Provider/Property/convention instead of calling `get()` early.
- [ ] Avoid `afterEvaluate` to wait for plugins.
- [ ] Do not generate artifacts/deploy/cause network side effects inside hooks.
- [ ] Do not apply external plugins just to trigger a hook.
- [ ] Test both application orders when authoring reusable plugins.
- [ ] Multi-project builds use the right targets; prefer convention plugins applied to individual projects.
- [ ] Watch plugin classpath/versions when integrating external plugins.
- [ ] Test Gradle configuration cache and task laziness.

## 16. Official Gradle Documentation

- [Gradle — PluginManager API](https://docs.gradle.org/current/javadoc/org/gradle/api/plugins/PluginManager.html): `apply`, `findPlugin`, `hasPlugin`, `withPlugin`, and callback contract.
- [Gradle — PluginContainer API](https://docs.gradle.org/current/javadoc/org/gradle/api/plugins/PluginContainer.html): `withId` and plugin instances.
- [Gradle — General Best Practices](https://docs.gradle.org/current/userguide/best_practices_general.html): avoiding plugin order dependence and `afterEvaluate`, using `withPlugin`.
- [Gradle — Avoiding Unnecessary Task Configuration](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html): `register`, `named`, `configureEach`, and eager APIs.
- [Gradle — Plugin Basics](https://docs.gradle.org/current/userguide/plugin_basics.html): plugin application and model.
- [Gradle — Implementing Gradle Plugins](https://docs.gradle.org/current/userguide/implementing_gradle_plugins.html): creating plugins and lifecycle.
- [Gradle — Binary Plugins](https://docs.gradle.org/current/userguide/implementing_gradle_plugins_binary.html): `Plugin<Project>`, classpath, and optional plugin integration.
- [Gradle — Application Plugin](https://docs.gradle.org/current/userguide/application_plugin.html): Application applying Java and providing `JavaApplication`/`run`.
- [Gradle — Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html): JavaPluginExtension, JavaCompile, and Test.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): configuration state reuse and side effects.
