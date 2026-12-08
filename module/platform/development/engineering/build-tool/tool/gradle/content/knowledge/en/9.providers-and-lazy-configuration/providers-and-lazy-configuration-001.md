# Why Lazy Configuration Is Necessary in Scalable Builds

## 1. Real-World Problem and Objectives

A small Java project might have only one module and a few dozen tasks. However, a large repository can consist of tens or hundreds of projects, many plugins, test tasks, code generation, documentation, packaging, and publishing. When a developer only wants to run **:app:test**, if Gradle still creates and configures all unrelated tasks, waiting time increases even though the source code being verified is very small.

**Lazy configuration** is a way of describing objects, tasks, and values so that Gradle only realizes, configures, and computes the parts actually needed for the requested build. It does not mean Gradle configures nothing; it enables avoiding unnecessary work while keeping relationships between configuration parts clear.

This lesson helps you:

- Distinguish **project configuration**, **task registration**, **task realization**, **task configuration**, and **task execution**.
- Explain why configuration cost grows with build scale and why task configuration avoidance shortens the feedback loop.
- Use **tasks.register**, **tasks.named**, **configureEach**, and **TaskProvider**; recognize eager APIs.
- Use **Provider<T>**, **Property<T>**, **map**, **flatMap**, **convention**, and **set(provider)** to wire data without reading too early.
- Distinguish task configuration avoidance from **configuration cache**, **up-to-date checks**, and **build cache**.
- Run a Java 17 example yourself, inspect which tasks are configured/executed, and evaluate scalable build design practices.

## 2. Where Does Cost Appear in the Gradle Lifecycle?

Gradle typically processes a build in three major phases:

~~~text
INITIALIZATION
  - Determine settings and projects participating in the build
                   |
                   v
CONFIGURATION
  - Apply build scripts/plugins
  - Register tasks, extensions, and declare relationships
  - Realize/configure required tasks
  - Compute the task graph
                   |
                   v
EXECUTION
  - Run selected tasks and required dependencies
  - Produce outputs, run tests, package...
~~~

In a multi-module build, it is not only **compileJava** and **test** that consume time. Code running during project configuration also has a cost: initializing plugins, registering/realizing tasks, scanning files, computing paths, resolving dependencies too early, invoking external processes, or performing network access.

If there are 200 modules and each module declares 30 tasks, the build graph may already contain around **6,000 declared tasks**. This number is only an illustrative scenario, not a Gradle rule; actual tasks depend on plugins and repository design. If every task is realized and configured even when not requested, the amount of wasted work grows sharply.

A conceptual model:

~~~text
Total response time
≈ initialization
+ configuring relevant projects/plugins
+ realizing and configuring required tasks
+ execution planning
+ actual task execution time
+ I/O/cache/network overhead
~~~

This is an analytical breakdown, **not an exact timing formula**. In Gradle, steps can be optimized, run in parallel, cached, or affected by the daemon, JVM, environment configuration, and plugins. The key point: **reducing task execution time does not automatically solve configuration time**, especially for very short commands such as **help**, **tasks**, or a small unit test.

## 3. “Register”, “Realize”, “Configure”, and “Execute” Are Different Things

Suppose there is a task named **generateDocs**:

1. **Register:** Gradle knows a task named `generateDocs` exists and holds a **TaskProvider** that can be passed elsewhere.
2. **Realize/create:** the actual **Task** object is created when needed.
3. **Configure:** actions declaring properties, inputs, outputs, and dependencies for the task are applied.
4. **Execute:** actions such as **doLast** or **@TaskAction** actually run to perform the work.

Creating a task with **tasks.create(...)** typically realizes/configures it immediately. Creating it with **tasks.register(...)** can leave it in a **registered-only** state if the build command does not need that task.

Groovy DSL example:

~~~groovy
tasks.register('generateDocs') {
    println 'CONFIG: generateDocs'
    doLast {
        println 'EXEC: generateDocs'
    }
}
~~~

- With **./gradlew -q help** in a build where no other configuration forces realization of **generateDocs**, neither of the two lines above needs to be printed.
- With **./gradlew -q generateDocs**, Gradle must realize/configure and run the task, so **CONFIG: generateDocs** followed by **EXEC: generateDocs** appear when configuration cache is not reused.
- **doLast** only runs when the task executes. The closure passed to **register** is a **configuration action** and may run after the build script is evaluated, or not run at all if the task is not needed.

You should not rely on **println** during configuration to perform business logic. It is only useful for observing the mechanism; when configuration cache is active, the configuration part may be reused without printing again.

## 4. Why Does Eager Configuration Make Builds Hard to Scale?

### 4.1. The Unrelated Tasks Problem

Suppose a build has tasks serving independent purposes:

~~~text
:app:test
:app:integrationTest
:app:dockerImage
:app:publish
:service:generateApiDocs
:service:verifyArchitecture
...
~~~

When running **:app:test**, most tasks in the list do not participate in the task graph. If plugins or build scripts use eager creation/configuration, Gradle can still spend time realizing and processing their configuration. A task might need to compute paths, initialize large objects, or trigger dependency resolution; multiplied across many modules, this becomes a significant cost.

**Do not infer that every task present in a project will execute.** Eager configuration increases work during **configuration**, even though **execution** still runs only the selected task and its dependencies.

### 4.2. Task Configuration Avoidance

Gradle provides an API set commonly called **configuration avoidance**:

| Task | Preferred API | Eager API to Limit |
| --- | --- | --- |
| Create a new task | **tasks.register('name')** | **tasks.create('name')**, bare **task name** syntax |
| Configure an existing task by name | **tasks.named('name') { ... }** | **tasks.getByName('name')**, referencing task by bare name causing realization |
| Configure all tasks of a type | **tasks.withType(Test).configureEach { ... }** | **tasks.withType(Test) { ... }** or iterating all tasks |
| Configure each task in a collection | **configureEach { ... }** | **all { ... }**, **whenTaskAdded { ... }** |
| Hold a task reference | **TaskProvider** | Forcing Task retrieval via **provider.get()** during configuration |
| Declare a task dependency | **dependsOn(taskProvider)** | Forcing task realization before wiring dependency |

A task created via **register** still has a name and is recognized by Gradle. You can declare a dependency on a **TaskProvider** without retrieving the Task instance yet:

~~~groovy
def generate = tasks.register('generate') {
    doLast {
        println 'Generated'
    }
}

tasks.register('consume') {
    dependsOn(generate)
    doLast {
        println 'Consumed'
    }
}
~~~

Run **./gradlew -q consume**:

~~~text
Generated
Consumed
~~~

The **dependsOn(generate)** relationship forces task **generate** to run before task **consume**; it does not require calling **generate.get()** during configuration.

### 4.3. Calling `register` Alone Does Not Guarantee Full Laziness

Counterproductive example:

~~~groovy
def report = tasks.register('report') {
    doLast { println 'Report' }
}

report.get() // forces task realization immediately while configuring the build script
~~~

**tasks.register** created a provider, but calling **get()** right afterward causes the task to be realized. Similarly, iterating **tasks.all { ... }** or using eager methods can cause lazily registered tasks to be realized en masse.

The rule of thumb is: **pass references and describe relationships**, and only retrieve actual values or objects when Gradle needs to execute or an API cannot avoid it. Eliminating early realization points is often just as important as replacing **create** with **register**.

## 5. The Provider API Makes Data Lazy Too

Task configuration avoidance handles **when a task object is created/configured**. The **Provider API** handles **when a value is computed or read**, and how values are linked together.

### 5.1. From Eager Values to Providers

Problem-prone approach:

~~~groovy
def label = project.findProperty('build.label') ?: 'local'

tasks.register('showLabel') {
    doLast {
        println 'label=' + label
    }
}
~~~

**findProperty** reads the input immediately during configuration. This snippet may still work, but the computation/read happens early. A lazier approach:

~~~groovy
def label = providers.gradleProperty('build.label').orElse('local')

tasks.register('showLabel') {
    doLast {
        println 'label=' + label.get()
    }
}
~~~

**providers.gradleProperty** creates a **Provider<String>** for the Gradle property; **orElse('local')** provides a default. The actual value is only requested inside the task action. When running **./gradlew -q showLabel -Pbuild.label=CI**, the line printed by the task is:

~~~text
label=CI
~~~

The benefit is not only timing: the data source and usage site are clearly described, making it easy to chain through **map**, **flatMap**, task properties, and input tracking.

### 5.2. Differences Between Provider<T> and Property<T>

| Type | Responsibility | Main Operations |
| --- | --- | --- |
| **Provider<T>** | Supplies a value computable on demand, typically read-only | **map**, **flatMap**, **orElse**, **get** |
| **Property<T>** | Typed property accepting a value or Provider source | **set**, **convention**, **get** |
| **RegularFileProperty** | Property for a file in Gradle's model | **set**, access file via provider |
| **DirectoryProperty** | Property for a directory in Gradle's model | **set**, **dir** |
| **ListProperty<T>**, **MapProperty<K,V>** | Typed collection properties | **add**, **put**, **set** |

- **set(value)** sets a direct value.
- **set(provider)** links the property to a source that can be computed later.
- **convention(defaultValue)** sets a default if no other value is supplied externally.
- **orElse(defaultValue)** creates a Provider with a fallback.
- **get()** requests the value immediately; it can fail when the Provider has no value, or trigger premature work if called during configuration.

Modern task design typically uses **Property<T>** for inputs and **RegularFileProperty/DirectoryProperty** for outputs, with **@Input**, **@OutputFile**, and **@OutputDirectory** so Gradle knows what the data serves.

### 5.3. `map` and `flatMap` to Transform or Chain Value Sources

**map** transforms a provided value into another value:

~~~groovy
def component = providers.gradleProperty('component').orElse('api')
def archiveName = component.map { value ->
    value + '-distribution'
}
~~~

**archiveName** remains a **Provider<String>**. There is no need to call **component.get()** during configuration. If another component needs that name:

~~~groovy
tasks.named('jar', Jar) {
    archiveBaseName.set(archiveName)
}
~~~

The **tasks.named('jar', Jar)** snippet requires the Java plugin to have already created the **jar** task, e.g., having **plugins { id 'java' }**; this is a Provider wiring example, not a standalone build file.

**flatMap** fits when the transformation returns **another Provider** and you want a flattened Provider chain. In scenarios connecting task outputs, it commonly takes the form:

~~~groovy
def outputFileProvider = producerTask.flatMap { task ->
    task.outputFile
}
~~~

This is an illustrative snippet: **producerTask** must be a **TaskProvider** of a task whose **outputFile** is of type `RegularFileProperty` or `Provider<RegularFile>`. Without those declarations, the snippet does not run standalone.

### 5.4. “Wire Early, Read Late”

Good model:

~~~text
Gradle property / environment provider
                |
                v
       map / flatMap / orElse
                |
                v
       Task's Property<T>
                |
                v
     Task action reads the value
~~~

A counterproductive approach is retrieving the value immediately and assigning it to a variable or file:

~~~groovy
def path = layout.buildDirectory.file('report.txt').get().asFile
~~~

This **get()** call may be syntactically valid, but it turns a lazy source into a `File` value immediately during configuration. When a task needs a file produced by another task, reading the output before the producing task runs is wrong in timing. Use Providers to wire data; Gradle can infer task relationships from providers that carry appropriate producer metadata.

**Not every Provider automatically creates a task dependency.** A Provider obtained from a String or from **providers.gradleProperty** does not inherently state “must run task X”. Automatic dependencies exist only when the Provider source is tied to a task producer/output via Gradle's APIs; in other cases, you must still declare **dependsOn** or use an appropriate `builtBy` file collection API.

## 6. Complete Gradle Example: Java 17 Project and Lazy Tasks

The following example uses **Groovy DSL**, with a root project, a Java library **:core**, and an application **:app**. The main project is where Gradle selects and configures tasks as needed. We add an optional task in root to observe the difference between registration and execution.

### 6.1. Directory Structure

~~~text
lazy-build-lab/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
├── core/
│   ├── build.gradle
│   └── src/main/java/lab/core/Greeting.java
└── app/
    ├── build.gradle
    └── src/main/java/lab/app/Main.java
~~~

The **gradlew**, **gradlew.bat**, and **gradle/wrapper/** files are generated from the Gradle Wrapper. If starting a new project with Gradle CLI installed, run **gradle wrapper** once, then use the repository's Wrapper for all commands. A JDK capable of running the chosen Gradle version and a Java 17 toolchain (available locally or provisioned via configuration) are required.

### 6.2. settings.gradle

~~~groovy
rootProject.name = 'lazy-build-lab'
include ':core', ':app'
~~~

Settings declares two subprojects. Having two projects in the build structure does not mean all of their tasks must be realized or executed on every invocation.

### 6.3. Root build.gradle

~~~groovy
plugins {
    id 'base'
}

def banner = providers.gradleProperty('lab.banner').orElse('Lazy build')

tasks.register('showBanner') {
    group = 'help'
    description = 'Print value from Provider'

    doLast {
        println 'Banner: ' + banner.get()
    }
}

tasks.register('optionalAudit') {
    group = 'verification'
    description = 'Sample task configured only when needed'

    println 'CONFIG: optionalAudit'

    doLast {
        println 'EXEC: optionalAudit'
    }
}
~~~

**Explanation:**

- **base** provides basic lifecycle tasks without turning root into a Java application.
- **banner** is a Provider; read inside the **showBanner** action.
- **optionalAudit** is registered with **register**. The **CONFIG** line sits inside the task's configuration action, while **EXEC** sits inside the task action.
- If running **./gradlew -q help**, Gradle does not need to configure **optionalAudit** because the command only requests help, unless another plugin/configuration requires realizing the task.
- If running **./gradlew -q optionalAudit**, the task needs to be configured and executed, so under normal configuration conditions both **CONFIG** and **EXEC** appear in order.

### 6.4. core/build.gradle

~~~groovy
plugins {
    id 'java-library'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

**core/src/main/java/lab/core/Greeting.java**

~~~java
package lab.core;

public final class Greeting {
    private Greeting() {
    }

    public static String forName(String name) {
        return "Xin chào, " + name + "!";
    }
}
~~~

### 6.5. app/build.gradle

~~~groovy
plugins {
    id 'application'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    implementation project(':core')
}

application {
    mainClass = 'lab.app.Main'
}
~~~

**app/src/main/java/lab/app/Main.java**

~~~java
package lab.app;

import lab.core.Greeting;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(Greeting.forName("Gradle"));
    }
}
~~~

The Java plugin of **:core** and the Application plugin of **:app** register many tasks. When you run **:app:run**, Gradle needs the **run** task along with classpath-building steps; because **:app** has **implementation project(':core')**, the tasks needed to provide JAR/classes from **:core** can participate in the task graph. The root task **optionalAudit** does not need to run.

### 6.6. Run Commands and Output

**Linux/macOS:**

~~~bash
./gradlew projects
./gradlew -q help
./gradlew -q showBanner
./gradlew -q showBanner -Plab.banner=CI
./gradlew -q optionalAudit
./gradlew -q :app:run
~~~

**Windows PowerShell:**

~~~powershell
.\gradlew.bat projects
.\gradlew.bat -q help
.\gradlew.bat -q showBanner
.\gradlew.bat -q showBanner -Plab.banner=CI
.\gradlew.bat -q optionalAudit
.\gradlew.bat -q :app:run
~~~

**Output printed by the `showBanner` action when no `lab.banner` property is supplied from any Gradle property source:**

~~~text
Banner: Lazy build
~~~

**Output of the `showBanner` action when passing `-Plab.banner=CI`:**

~~~text
Banner: CI
~~~

**Two lines printed by configuration and action of `optionalAudit` when invoking that task in a build not reusing configuration cache:**

~~~text
CONFIG: optionalAudit
EXEC: optionalAudit
~~~

**Stdout of the Java program when running `:app:run`:**

~~~text
Xin chào, Gradle!
~~~

Gradle may print additional logs, daemon notices, task statuses, cache messages, or system prompts. The output blocks above describe only the lines intentionally printed by our example, without assuming all Gradle logs remain invariant.

Running **./gradlew -q help** does not mean Gradle has run tests or compilation; even though it knows the structure of **:core** and **:app**, actual build tasks are only selected if required by the command or dependencies.

### 6.7. Verifying Java Standalone with `javac`

To separate Java logic from Gradle DSL, you can compile the plain code using the JDK:

~~~bash
mkdir -p out
javac --release 17 -d out core/src/main/java/lab/core/Greeting.java app/src/main/java/lab/app/Main.java
java -cp out lab.app.Main
~~~

**Stdout:**

~~~text
Xin chào, Gradle!
~~~

On Windows PowerShell, create the **out** directory with **New-Item -ItemType Directory -Force out** and then run **javac** and **java** with equivalent arguments. Manual compilation proves the Java source is valid, whereas the **:app:run** task verifies plugins, project dependencies, and how Gradle handles the build.

## 7. Example of Input Data and Output Files with Provider

As a build grows, many tasks do more than print messages—they produce files. Gradle needs clear knowledge of **inputs**, **outputs**, and **producer–consumer relationships**. If a file is read during configuration before its producer task creates it, the build easily gets out of order and becomes hard to optimize.

The example below is **a standalone `build.gradle` replacing the root example in section 6.3**; it illustrates a typed custom task, so do not paste both `build.gradle` files from the two sections into the same location. You can use it in a new Gradle project (any settings) to run the sample tasks.

~~~groovy
import org.gradle.api.DefaultTask
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.provider.Property
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.TaskAction

plugins {
    id 'base'
}

abstract class WriteMessage extends DefaultTask {
    @Input
    abstract Property<String> getMessage()

    @OutputFile
    abstract RegularFileProperty getDestination()

    @TaskAction
    void writeMessage() {
        File target = destination.get().asFile
        target.parentFile.mkdirs()
        target.setText(message.get() + '\n', 'UTF-8')
    }
}

def sourceText = providers.gradleProperty('message.text').orElse('Hello from Gradle')

def producer = tasks.register('writeMessage', WriteMessage) {
    message.convention(sourceText)
    destination.set(layout.buildDirectory.file('generated/message.txt'))
}

tasks.register('printMessage') {
    def producedFile = producer.flatMap { task -> task.destination }
    inputs.file(producedFile)

    doLast {
        println producedFile.get().asFile.getText('UTF-8').trim()
    }
}
~~~

Design points:

1. **WriteMessage** is a custom task with **@Input Property<String>** and **@OutputFile RegularFileProperty**, so Gradle knows the required value and the generated file.
2. **sourceText** is a Provider and does not need immediate evaluation.
3. **producer** is a TaskProvider created with **register**.
4. **producer.flatMap** obtains a Provider for the output from the producer task, preserving the link to the task producing the file.
5. **inputs.file(producedFile)** declares the input file of **printMessage**. When Gradle recognizes a file input provider tied to a producer task output, the task dependency is inferred for the corresponding graph.
6. **doLast** reads the file only when the task runs, after the producer has created the output; no File IO happens during configuration.

Run:

~~~bash
./gradlew -q printMessage
./gradlew -q printMessage -Pmessage.text=FromCI
~~~

**Lines printed by the `printMessage` task across the two invocations:**

~~~text
Hello from Gradle
~~~

and:

~~~text
FromCI
~~~

The **writeMessage** task creates **build/generated/message.txt** accordingly. When inputs are unchanged and outputs remain valid, tasks with complete input/output declarations can be marked up-to-date; this depends on Gradle recognizing input/output state, not a guarantee of identical behavior in every circumstance.

In real projects, it is best to place reusable task types in **build-logic** or a plugin rather than copying the same class across many **build.gradle** files. That keeps configuration consistent and reduces duplicated logic.

## 8. Optimizations at Different Layers: Do Not Lump Everything Under “Lazy”

| Mechanism | What Work Does It Reduce? | When Is It Useful? | Limitations |
| --- | --- | --- | --- |
| **Task configuration avoidance** | Avoids realizing/configuring unneeded tasks. | Builds with many tasks, short commands, many modules. | Does not skip evaluating build scripts of all projects by itself. |
| **Provider/Property** | Defers value computation, describes data sources, and links task inputs/outputs. | Values come from CLI, environment, other tasks, or output files. | **get()** or poorly timed side effects still cause eager work. |
| **Configuration cache** | Stores and reuses configuration/task graph results when relevant inputs do not change. | Repeated build commands. | Build logic/plugins must be compatible; on a cache miss, configuration still runs. |
| **Up-to-date checks** | Skips task execution if inputs/outputs match the previous state. | Re-runs on a workspace with few changes. | Does not replace configuration avoidance or task graph configuration. |
| **Build cache** | Reuses eligible task outputs from cache. | Repeated builds locally/in CI, shareable cache. | Tasks must declare inputs/outputs and satisfy caching requirements. |
| **Parallel execution** | Runs independent tasks/projects concurrently when safe. | Multi-core machines, independent tasks. | Does not fix configuration code relying on mutable/non-thread-safe state. |

**Important scenario:** A build may re-run quickly thanks to the **build cache**, yet **help** remains slow because scripts configure thousands of tasks eagerly. Conversely, a build with very lazy registration still has to run time-consuming compile/test tasks when sources change.

### 8.1. Configuration Cache Does Not Replace Configuration Avoidance

You can inspect configuration cache behavior:

~~~bash
./gradlew help --configuration-cache
./gradlew help --configuration-cache
~~~

The first run may store an entry, and the next run may reuse it if configuration inputs have not changed and build logic/plugins are compatible. Configuration cache stores the **result of configuration** to avoid redoing it; task configuration avoidance reduces **configuration cost when recomputation is needed** (such as on a cache miss or first run). They complement each other.

Do not assume lazy configuration automatically makes plugins configuration-cache compatible. Actions accessing **Project** during execution, holding unsupported objects, making network calls, or reading state outside tracked inputs can still cause problems. When enabling the cache, read the error report and fix the root cause instead of permanently suppressing errors.

### 8.2. Provider Does Not Automatically Parallelize Everything

A Provider describes data that can be supplied later; it is not a thread or asynchronous Future. **map** and **flatMap** may be evaluated when Gradle needs the value, but they do not mean an expensive calculation runs on a background thread for free. Do not place network calls, scans of thousands of files, or shell launches inside a Provider just hoping it will become faster.

The core benefit is **avoiding computation when unused** and **inspectable data wiring**, not automatically adding CPU power or offloading work to another process.

## 9. Designing Scalable Gradle Builds

### 9.1. Keep Project Configuration Lean and Purposeful

A plugin applied to each module can register many tasks. Avoid having every module compute heavy configuration unnecessarily:

- Apply plugins only to projects that genuinely need them; for instance, not every module needs publishing, Docker, or reporting plugins.
- Put shared code into **convention plugins** or reusable build logic once stable enough.
- Register tasks via **register** and configure task groups via **configureEach**.
- Use **pluginManager.withPlugin('java') { ... }** when adjusting tasks only if a plugin is actually applied.
- Avoid iterating over all tasks/projects, resolving every configuration, or scanning the entire filesystem at the top level.
- Separate fast tests and deep verification tests into clear tasks/quality gates so a small command does not pull in unrelated work.

### 9.2. A Task's Configuration Should Only Modify That Task Itself

An antipattern in lazy configuration:

~~~groovy
def checkTask = tasks.register('checkX')

tasks.register('verifyX') {
    checkTask.get().dependsOn(this)
}
~~~

Here, the configuration action of **verifyX** mutates **checkX**. Because **verifyX** might be configured late or not configured at all, adding this dependency is unreliable, and **get()** forces realization of the other task.

Correct pattern:

~~~groovy
def verifyTask = tasks.register('verifyX') {
    doLast {
        println 'Verified'
    }
}

tasks.register('checkX') {
    dependsOn(verifyTask)
    doLast {
        println 'Checked'
    }
}
~~~

Task **checkX** declares the dependency inside **its own** configuration action. **./gradlew -q checkX** prints:

~~~text
Verified
Checked
~~~

The relationship is explicit without realizing **verifyX** before needed.

### 9.3. Distinguish `dependsOn` and `mustRunAfter`

**dependsOn(taskProvider)** forces the dependency task into the graph when the consumer task is selected. **mustRunAfter(taskProvider)** only enforces ordering **if both tasks are already selected**; it does not cause the other task to run on its own. Example:

~~~groovy
def prepare = tasks.register('prepare') {
    doLast { println 'Prepare' }
}

tasks.register('packageData') {
    dependsOn(prepare)
    doLast { println 'Package' }
}

tasks.register('inspectData') {
    mustRunAfter(prepare)
    doLast { println 'Inspect' }
}
~~~

Running **./gradlew -q inspectData** only needs to print **Inspect**; **prepare** does not run automatically because **mustRunAfter** does not create a dependency. Running **./gradlew -q packageData** prints **Prepare** then **Package**. Use **dependsOn** for relationships requiring data/work; only use **mustRunAfter** when ordering matters if two independent tasks happen to be selected together.

### 9.4. Do Not Trade Correctness for Speed

A task that configures quickly but fails to declare inputs/outputs or has out-of-scope side effects will break up-to-date checks and the build cache. Do not read another task's output before it runs, do not leak secrets into logs, do not delete another module's files during configuration, and do not skip mandatory quality-gate tasks just to “shrink the task graph”.

Good lazy configuration must preserve **correct dependencies, correct data, and correct results**. Performance is a byproduct of a clean build model with minimal redundant work.

## 10. Measuring and Verifying Benefits

### 10.1. Avoid Comparing a Single Run

Gradle timings depend on daemon/JVM warm-up, caches, OS, CPU, I/O, dependency download speed, and source state. To evaluate a change:

1. Use the same **Gradle Wrapper**, JDK, same machine or runner, and same build inputs.
2. Pick a cheap command like **./gradlew help** to observe configuration overhead.
3. Pick a realistic command like **:app:compileJava**, **:app:test**, or **:app:run** to observe actual task needs.
4. Run multiple iterations and record the median or timing distribution rather than comparing a single measurement.
5. Separate **configuration cache enabled/disabled** conditions clearly; cache hits and cache misses are not the same test.
6. Use a **Build Scan** or profiling report to see in which phase tasks are realized; follow your team's policy on sharing build scans/logs.

### 10.2. Appropriate Inspection Commands

~~~bash
./gradlew help
./gradlew :app:run --dry-run
./gradlew :app:build
./gradlew help --configuration-cache
./gradlew help --configuration-cache
~~~

**--dry-run** simulates selected tasks without executing task actions, helping observe the task graph, though it **does not prove lazy configuration eliminated configuration of all tasks**.

A **Build Scan** can show which tasks were created immediately, realized during configuration, created during task graph calculation, or never created. The usual goal is reducing tasks created/configured too early; do not measure success by having the smallest total number of “registered” tasks, because there are many valid tasks the build needs to know about.

You can use **--profile** for timing reports in some versions/builds, though features and detail vary by Gradle version; prefer official profiling tools supported by the repository's actual Gradle version. If using **--scan**, confirm you are permitted to upload build metadata to the scan service under your organization's policy.

### 10.3. Before–After Analysis Example

Suppose after migrating a custom plugin from **tasks.create** to **tasks.register** and replacing **tasks.all { ... }** with **configureEach**, a **help** command realizes fewer tasks. That is **direct evidence of reduced configuration work**, but it is not enough to conclude every build is faster: other plugins, project configuration, caching, I/O, and test execution can still dominate.

A sound evaluation requires **realized/configured task count**, **configuration time**, **total duration of representative commands**, and **correctness** of outputs/tests. If the task graph changes unexpectedly, prioritize fixing dependency relationships rather than claiming it as an optimization.

## 11. Common Pitfalls When Adopting Lazy Configuration

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Switched **create** to **register** but time did not improve | Still calling **get()**, **all()**, iterating tasks, or another plugin configures eagerly | Trace where tasks are realized; use providers and **configureEach** consistently |
| Custom task does not run when another task is invoked | **dependsOn** was placed inside a configuration action of a task that might not be realized | Have the consumer task declare its own dependencies using a TaskProvider |
| **Task with name ... not found** | **named** was called before the task/plugin created that name | Check plugin, task name, and registration timing; use plugin callbacks when needed |
| **No value available** | **get()** called when Provider has no value | Use **orElse**, **convention**, or validate required inputs |
| Task runs before input file is generated | Directly reading `File`, missing input/output or dependency declarations | Use `RegularFileProperty` and a Provider carrying producer metadata or **dependsOn** |
| **afterEvaluate** starts behaving unpredictably | Relying on ordering of callbacks/instances created eagerly | Migrate to lazy APIs and configure tasks in the right place |
| **Configuration cache** reports errors | Execution action references `Project` or unsupported state; reading untracked inputs | Read the cache report, separate configuration from action, use typed task properties |
| Repeat builds are fast but first build is slow | Benefiting from cache hits, while configuration cache miss is still expensive | Optimize eager configuration and measure under cache-miss conditions |
| Task does not run on **help** and seems missing | Task is registered but not selected/realized | Use **tasks** to inspect, invoke the appropriate task when needed |
| Tasks register thousands of times and startup is still slow | Registration itself, plugins/scripts, or project evaluation still has cost | Reduce redundant configuration, review plugin/task scope, profile |
| Task output changes without Gradle noticing | Incomplete input/output declarations or out-of-model side effects | Fix task inputs/outputs declarations, avoid invalid caching |
| Switched to Provider but code became hard to read | Long transformation chains with unclear sources | Name providers by domain intent, extract convention plugins, add validation |

**Note:** Do not fix a “missing output” error by calling **provider.get()** at the top level to inspect the file and manually run tasks. That typically breaks ordering or reconfigures prematurely. Start from **which object produces the file**, **which object needs the file**, and wire them with dependency-tracking Gradle APIs.

## 12. Review Questions and Practice Exercises

### Exercise A: Observe Realized Tasks

In the **lazy-build-lab** example, run **./gradlew -q help**, then **./gradlew -q optionalAudit**. Note when **CONFIG: optionalAudit** and **EXEC: optionalAudit** appear. Try adding a **println** line at the top level of **build.gradle** to see the difference between **project configuration** and **task configuration**. Remove the line after observing.

### Exercise B: Convert Eager Code to Lazy

Given the old snippet:

~~~groovy
def packageTask = tasks.create('packageX') {
    doLast { println 'Package X' }
}

tasks.all {
    group = 'misc'
}

tasks.create('verifyX') {
    dependsOn(packageTask)
}
~~~

Replace this with **register** and **configureEach**, preserving the dependency relationship. If changing the group of all tasks just for display convenience, reconsider the need: overriding the group of every plugin task can be surprising. Most importantly, avoid forcing realization of all tasks during configuration.

One API solution (preserving the prompt's group-change requirement):

~~~groovy
def packageTask = tasks.register('packageX') {
    doLast { println 'Package X' }
}

tasks.configureEach {
    group = 'misc'
}

tasks.register('verifyX') {
    dependsOn(packageTask)
}
~~~

### Exercise C: Provider and CLI Input

With **showBanner** in the Java 17 example, run:

~~~bash
./gradlew -q showBanner
./gradlew -q showBanner -Plab.banner=Release
~~~

Compare the outputs and explain why **banner** does not need to be read at the top of **build.gradle**. If you want to write it to a file, create a task type with **@Input Property<String>** and **@OutputFile RegularFileProperty**, like the pattern in section 7.

### Exercise D: Distinguish Caches

Run **:app:build** twice without changing sources and compare **UP-TO-DATE** tasks; if build cache is configured and tasks are eligible, you may also see **FROM-CACHE**. Next, run **help --configuration-cache** twice. Note what work each mechanism skips and why results can differ across machines.

### Self-Check Questions

1. What does **TaskProvider** represent and why do we usually not need to call **get()**?
2. Does **tasks.register** always guarantee zero configuration cost?
3. What is the difference between **tasks.withType(Test).configureEach { ... }** and **tasks.withType(Test) { ... }**?
4. When is **Provider.map** more appropriate than **Provider.flatMap**?
5. How does **dependsOn(taskProvider)** differ from **mustRunAfter(taskProvider)**?
6. Why do **configuration cache** and **task configuration avoidance** complement each other?
7. Does a Provider obtained from **-P** automatically imply a producer task must run?
8. Why can switching from **tasks.create** to **tasks.register** expose bugs that depended on configuration order?
9. What metrics should be used to evaluate the benefits of migrating to lazy configuration?

**Suggested Answers:** (1) A task reference that does not force realization; (2) no, registration still has cost and realization can still be forced; (3) `configureEach` defers the action per needed task, whereas the older form configures eagerly; (4) `map` turns T into U, while `flatMap` connects T to a `Provider<U>`; (5) `dependsOn` requires the prior task to run, while `mustRunAfter` only orders them if both run; (6) lazy configuration optimizes cache misses and first-time configuration, while the cache reuses configuration afterward; (7) no; (8) unneeded tasks may not be created so misplaced side effects disappear; (9) realized/configured task count, timings, task graph, and test results.

## 13. Conclusion

Lazy configuration is essential for scalable builds because **the cost of declaring and configuring thousands of tasks can far exceed the work a single command actually needs**. Gradle lets you register tasks via **TaskProvider**, configure them with **named/configureEach**, and wire data via **Provider/Property** so tasks, values, and files are used only when needed.

The ultimate goal is not merely trimming a few log lines or hiding tasks from a list. A healthy build must have a **correct task graph**, **accurately declared inputs/outputs**, **reasonable configuration time**, **verifiable caching**, and **logic independent of accidental task creation order**. These foundations keep small commands responsive as a repository grows from one module to hundreds.

### Official Gradle Documentation

- [Avoiding Unnecessary Task Configuration](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html)
- [Properties and Providers](https://docs.gradle.org/current/userguide/properties_providers.html)
- [Best Practices for Tasks](https://docs.gradle.org/current/userguide/best_practices_tasks.html)
- [Best Practices for Performance](https://docs.gradle.org/current/userguide/best_practices_performance.html)
- [Build Lifecycle](https://docs.gradle.org/current/userguide/build_lifecycle.html)
- [Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html)
- [Configuration Cache Requirements](https://docs.gradle.org/current/userguide/configuration_cache_requirements.html)
- [Working with Task Inputs and Outputs](https://docs.gradle.org/current/userguide/incremental_build.html)
