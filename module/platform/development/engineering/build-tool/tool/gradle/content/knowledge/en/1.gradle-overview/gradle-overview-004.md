# Declarative Builds, Task Graphs, and Programmable Extensibility in Gradle

## 1. The Big Picture: Gradle Turns a Project Description into Ordered Work

When building a Java application, we often need to compile source code, run tests, package a JAR, generate documentation, or prepare a distribution. If we write a manual sequence of commands, the author has to remember which step must run first, which step can be skipped, and how to repeat the workflow on another machine.

Gradle solves this problem with three interconnected ideas:

| Idea | Question Addressed | Representation in Gradle |
| --- | --- | --- |
| **Declarative build** | What components, configurations, and outputs does the project need? | `plugins`, `repositories`, `dependencies` blocks; registering and configuring tasks via DSL |
| **Task graph** | Given the requested goal, which tasks need to run and which must precede others? | `Task` and relationships such as `dependsOn`, `mustRunAfter`, `finalizedBy` |
| **Programmable extensibility** | How do we define new build rules and reuse them? | Groovy/Kotlin DSL, custom tasks, task classes, plugins, convention plugins |

You can visualize the processing flow:

```text
User requests a build goal
                |
                v
Build scripts + plugins declare the project model
                |
                v
Gradle selects tasks and builds the dependency graph
                |
                v
Gradle decides order and run/skip status
                |
                v
Task actions perform the actual work
```

Important point: Gradle **does not merely execute each line in `build.gradle` sequentially**. The build script is used to configure the build model; actions inside tasks are executed when those tasks belong to the execution plan.

## 2. What Does "Declarative" Mean in Gradle?

A declarative configuration tells Gradle **what is needed** and **what relationships exist**, then lets Gradle plan execution. For example, applying the `java` plugin means the project wants to use Java build conventions; Gradle adds tasks such as `compileJava`, `test`, and `jar`.

```groovy
// build.gradle (Groovy DSL)
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.10.2'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
```

Here:

- `plugins` declares the build capabilities the project uses. The `java` plugin creates configurations, source inputs, tasks, and task relationships by convention.
- `repositories` declares where Gradle searches for external libraries.
- `dependencies` declares libraries needed for the `testImplementation` scope. This is a **library dependency relationship**, distinct from dependency relationships between tasks.
- `tasks.named('test', Test)` configures the existing test task; `useJUnitPlatform()` selects the JUnit 5 test execution platform.

However, "declarative" **does not mean** `build.gradle` is purely static data. Both Groovy DSL and Kotlin DSL are executable code. Developers can still use variables, conditionals, functions, classes, and Gradle API calls. The value of the declarative approach is building a model that Gradle understands; you should prefer declaring properties, relationships, and inputs/outputs rather than performing all work directly during configuration.

Compare two mindsets:

- **Error-prone:** "Whenever Gradle reads the build file, immediately call the compiler and copy files." This creates side effects during the configuration phase, even when the user only wants to view help.
- **More appropriate:** "There is a compilation task; the packaging task depends on compilation output; execute actions only when the task is actually selected." Gradle can skip unnecessary work, check inputs/outputs, and reuse results when appropriate.

## 3. Runnable Example: Defining Goals and Letting Gradle Build the Task Graph

Create a small project directory with two files:

```text
gradle-graph-demo/
├── settings.gradle
└── build.gradle
```

Contents of `settings.gradle`:

```groovy
rootProject.name = 'gradle-graph-demo'
```

Contents of `build.gradle`:

```groovy
plugins {
    id 'base'
}

tasks.register('prepareDocs') {
    group = 'documentation'
    description = 'Prepare documentation content'

    doLast {
        println '1. Chuẩn bị tài liệu'
    }
}

tasks.register('renderDocs') {
    group = 'documentation'
    description = 'Generate documentation from prepared content'
    dependsOn('prepareDocs')

    doLast {
        println '2. Kết xuất tài liệu'
    }
}

tasks.register('publishPreview') {
    group = 'documentation'
    description = 'Create a documentation preview'
    dependsOn('renderDocs')

    doLast {
        println '3. Tạo bản xem trước'
    }
}
```

Explanation:

- `tasks.register` **registers** a task; this is the declaration style aligned with Gradle's configuration avoidance mechanism.
- `group` and `description` make the task easier to discover when listing tasks or viewing help.
- `dependsOn('prepareDocs')` creates a dependency edge: to run `renderDocs`, `prepareDocs` must be handled first.
- `doLast { ... }` is the **execution action** of the task. The `println` statements do not run simply because Gradle reads `build.gradle`.

If the project already has a Gradle Wrapper, run in the project directory:

```bash
./gradlew -q publishPreview
```

On Windows PowerShell use `.\gradlew.bat -q publishPreview`. If this is a new project without a Wrapper yet, you can run `gradle -q publishPreview` when Gradle is installed on the machine, then run `gradle wrapper` to generate the Wrapper. The Wrapper should be placed under version control so team members use the same Gradle version.

With the contents above, the standard output when using `-q` is:

```text
1. Chuẩn bị tài liệu
2. Kết xuất tài liệu
3. Tạo bản xem trước
```

Even though the user only requested `publishPreview`, Gradle automatically finds the two prerequisite tasks. The graph is:

```text
prepareDocs ──> renderDocs ──> publishPreview
       (arrow indicates "must complete before")
```

Running `./gradlew -q prepareDocs` alone prints only the first line. Tasks not in the execution plan are not executed merely because they were declared.

## 4. Task Graph: What Does Gradle Actually Plan?

A **task** is a named unit of work in a Gradle project, such as `:compileJava` or `:publishPreview`. A task can contain actions, have dependencies, and define inputs/outputs. A full name like `:subproject:test` consists of the project path and the task name.

The **task graph** is a directed graph consisting of the tasks selected for that run and their relevant dependency/ordering constraints. For normal dependencies, the graph must be acyclic: if A needs B, B needs C, and C needs A, no valid order can be determined, and Gradle reports an error.

The graph **does not necessarily include every registered task**. It is determined from the goals the user requested, relationships declared by plugins/build scripts, and current configuration. Given a valid graph, Gradle can execute tasks in an order satisfying dependency constraints; independent tasks have no ordering guarantee unless appropriate constraints are specified.

Distinguish common relationships:

| API | Meaning | Pulls the Other Task into the Execution Plan? |
| --- | --- | --- |
| `dependsOn('x')` | This task requires task `x` to be processed first | **Yes** |
| `mustRunAfter('x')` | If both are selected, this task must run after `x` | **No** |
| `shouldRunAfter('x')` | Prefers running after `x` if Gradle can do so | **No** |
| `finalizedBy('x')` | Registers task `x` as a finalizer step for this task | **Yes**, when the finalized task runs under the finalizer mechanism |
| `onlyIf { ... }` | Condition for running this task's own action | Creates no new task dependency |

Example added to the end of `build.gradle` from section 3:

```groovy
tasks.register('auditDocs') {
    group = 'documentation'
    mustRunAfter('prepareDocs')

    doLast {
        println 'Kiểm tra tài liệu'
    }
}
```

Running `./gradlew -q auditDocs` **does not** automatically run `prepareDocs`: `mustRunAfter` only specifies ordering if both are present. Conversely, when running `./gradlew -q auditDocs prepareDocs`, Gradle processes `prepareDocs` before `auditDocs`. If the check **must** have the preparation step, declare `dependsOn('prepareDocs')`.

`finalizedBy` is suited for cleanup or final reporting actions; it differs from `dependsOn` in purpose and how Gradle schedules it. Do not use `mustRunAfter` as a substitute for a true data dependency.

A common point of confusion: the **library dependency graph** (for example, which JARs JUnit depends on) and the **task graph** (for example, `test` needing `testClasses` first) are two different concerns. Plugins can connect them by configuring classpaths and task inputs, but the two concepts should not be conflated.

## 5. Three Phases of a Gradle Run

To understand why declaration and execution are separated, you need to grasp the build lifecycle:

1. **Initialization:** Gradle determines the build and participating projects, reading configurations like `settings.gradle`.
2. **Configuration:** Gradle evaluates necessary build scripts/plugins, creates or registers the task model, and configures relationships. Goal selection and task planning are built on this model.
3. **Execution:** Gradle processes the selected tasks according to graph constraints and decides whether a task needs to run its actions.

In the example, calls to `tasks.register(...)` and `dependsOn` configuration belong to the build model; the `println` statements inside `doLast` belong to task actions in the execution phase.

Therefore, the following snippet is a common design mistake:

```groovy
// Do not place this side effect at the top level of build.gradle.
println 'I run during project configuration'
```

Even `./gradlew help` can print the line above when the script is evaluated, even though the user did not request any documentation task. When you need to generate files, invoke external tools, or connect to services, put that behavior inside an appropriate task and clearly declare inputs/outputs.

**Performance note:** Gradle has mechanisms such as configuration avoidance and configuration cache, so not every run re-evaluates all configuration blocks in full. The three-phase model remains the foundational mental model; write tasks compatible with lazy configuration and cached configuration.

## 6. The Power of Plugins: From a Few Declarations to an Entire Build Pipeline

In real Java projects, we rarely write `compileJava`, `processResources`, `classes`, `jar`, or `test` ourselves. The `java` plugin provides standardized tasks, dependency configurations, and relationships.

Example of a minimal `build.gradle` for a Java application/library:

```groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.10.2'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
```

Key points:

- `java.toolchain` requests a Java 21-compatible compiler/JDK for the appropriate tasks; the environment must have the toolchain or be configured so Gradle can provision a suitable toolchain.
- The `java` plugin knows conventional source directories such as `src/main/java` and `src/test/java`.
- `jar` needs compiled classes and processed resources to package; `test` uses compiled code for testing. The plugin declares most relationships on the learner's behalf.
- From `./gradlew build`, Gradle selects the additional tasks required for the verification/packaging cycle per plugin configuration. It should not be assumed that every task in the list must execute its action on every build.

Familiar goal names:

| Command | Typical Purpose When Using the `java` Plugin |
| --- | --- |
| `./gradlew tasks` | Lists tasks organized by group |
| `./gradlew compileJava` | Compiles main Java sources |
| `./gradlew test` | Runs configured tests |
| `./gradlew jar` | Creates a JAR from appropriate outputs |
| `./gradlew build` | Executes the verification and packaging chain set up by the plugin |

The actual structure of the task graph can change when plugins, subprojects, or new configurations are added; inspect tasks rather than memorizing a fixed list of dependency edges for all projects.

## 7. Programmable Extensibility: Declaring New Tasks and Developing New Task Types

Gradle supports extensibility at multiple levels:

1. **Configuring existing tasks:** Use plugins and adjust task properties, such as `tasks.named('test', Test)`.
2. **Registering custom tasks:** Use `tasks.register` and `doLast` to represent a project-specific step.
3. **Defining task types:** Create a class extending `DefaultTask` with input/output properties and a method annotated with `@TaskAction`.
4. **Packaging into plugins:** When multiple projects need the same rules, move the logic into a plugin or convention plugin for reuse instead of copying code.

Below is a **standalone runnable** example of a task type. Place the entire snippet below into `build.gradle` of a new Gradle directory (with `settings.gradle` as in section 3):

```groovy
plugins {
    id 'base'
}

// Using fully qualified class names so the example fits directly inside build.gradle.
abstract class WriteBanner extends org.gradle.api.DefaultTask {
    @org.gradle.api.tasks.Input
    abstract org.gradle.api.provider.Property<String> getBanner()

    @org.gradle.api.tasks.OutputFile
    abstract org.gradle.api.file.RegularFileProperty getDestination()

    @org.gradle.api.tasks.TaskAction
    void writeBanner() {
        File target = destination.get().asFile
        target.parentFile.mkdirs()
        target.setText(banner.get() + '\n', 'UTF-8')
    }
}

tasks.register('writeBanner', WriteBanner) {
    banner.set('Gradle là công cụ build')
    destination.set(layout.buildDirectory.file('generated/banner.txt'))
}
```

Run:

```bash
./gradlew -q writeBanner
```

The task creates `build/generated/banner.txt` with contents:

```text
Gradle là công cụ build
```

On Windows, you can read the file with `Get-Content build/generated/banner.txt`; on Unix systems use `cat build/generated/banner.txt`.

Here, `@Input` tells Gradle that the generated content depends on the value of `banner`; `@OutputFile` declares the output file; `@TaskAction` identifies the method performing the work. The output path is provided via `layout.buildDirectory.file(...)` instead of hardcoding paths, integrating cleanly with Gradle's provider model.

When inputs and outputs have not changed, the next run can be marked `UP-TO-DATE` and skip the action. **Declaring inputs/outputs does not automatically guarantee a task can use the build cache**: custom tasks must satisfy additional conditions, typically including `@CacheableTask` and deterministic behavior without hidden state. Also, `UP-TO-DATE` does not mean the task was absent from the task graph; the task can be in the plan while its action is skipped.

Design note: the example places the task class directly in `build.gradle` for easy experimentation. In larger builds, move classes and plugins into a dedicated place for build logic (such as `buildSrc` or an included build for convention plugins), write appropriate tests, and keep `build.gradle` files primarily for declaring configuration.

## 8. From Individual Tasks to Plugins and Shared Conventions

A Gradle plugin can:

- Create or configure tasks and task types.
- Add extensions so projects can declare options via DSL.
- Add dependency configurations, rules for using other plugins, and task graph relationships.
- Standardize workflows across multiple modules, such as ensuring all Java libraries share the same toolchain, testing setup, and packaging.

For example, instead of copying a long Java/test configuration block across five modules, a team can write a convention plugin so each module only applies that plugin and declares what is unique to the module. Actual tasks are still orchestrated by Gradle according to the graph.

**When to choose which?** A small operation specific to one project can use `tasks.register`. When inputs/outputs need clear definition and behavior needs testing, create a task type. When the same rules apply to multiple projects, package them into a plugin. Avoid overusing custom code when standard plugins already provide a solid solution.

Because Groovy/Kotlin DSL is executable code, Gradle is more flexible than data-only configurators. With that power comes the responsibility to keep build logic clear, define inputs/outputs explicitly, and avoid uncontrolled side effects.

## 9. Inspecting and Verifying Instead of Guessing What Gradle Will Run

Run the following commands in the example from section 3:

```bash
./gradlew tasks --all
./gradlew help --task publishPreview
./gradlew publishPreview --dry-run
./gradlew -q publishPreview
```

- `tasks --all` lists tasks Gradle exposes, useful for finding registered task names and tasks from plugins.
- `help --task ...` shows the description and details of a specific task.
- `--dry-run` shows the tasks expected to be processed **without running task actions**; `SKIPPED` lines in this mode are due to dry-run and are not sufficient to conclude a normal task is `UP-TO-DATE`.
- Omit `--dry-run` to observe real actions. With the section 3 example, `-q` leaves only the three `println` lines noted earlier.

If you want to investigate performance, observe `UP-TO-DATE`, `FROM-CACHE`, or `NO-SOURCE` statuses in logs when the corresponding conditions exist. Do not assume every task is cached: some tasks declare no outputs, have side effects, or are not configured to be cacheable.

When working with multi-module builds, run `./gradlew :module-name:taskName` to select the exact task belonging to that project. Gradle may still include tasks from other projects if the dependency graph requires them.

## 10. Common Errors and Fixes

| Symptom or Misconception | Cause | Appropriate Approach |
| --- | --- | --- |
| Even `help` modifies files or calls external services | Side effects placed at the top level of the build script | Move work into `@TaskAction`/`doLast` of a declared task |
| Running task B fails to run required task A | Only `mustRunAfter('A')` was used | Use `dependsOn('A')` if B truly requires A |
| Task runs but previous results are not recognized | Inputs/outputs not accurately declared or work has side effects | Use a task type with properly annotated properties; avoid hidden state |
| Second run prints nothing and looks broken | Gradle determined the task did not need to rerun | Inspect task status/logs and distinguish `UP-TO-DATE` from failure |
| Build scripts bloat and repeat across modules | Copying the same rules into multiple files | Create shared task classes or convention plugins |
| Task dependency exists but program cannot read expected file | `dependsOn` only orders execution; it does not pass data automatically | Clearly declare input/output files and wire providers properly |
| Order of two independent tasks varies | No ordering constraint exists | Declare a real dependency or `mustRunAfter` when only ordering is needed |
| Task registration slows down configuration | Eagerly configuring/creating tasks or doing heavy work during configuration | Prefer `tasks.register`, `tasks.named`, and providers; measure before optimizing |

## 11. Practice Exercises and Check Your Understanding

**Exercise 1 — Predict the graph.** Based on the three tasks `prepareDocs`, `renderDocs`, and `publishPreview` in section 3, predict the output of `./gradlew -q renderDocs`. Answer: only the two lines "1. Chuẩn bị tài liệu" and "2. Kết xuất tài liệu", in that exact order because `renderDocs` depends on `prepareDocs`.

**Exercise 2 — Experiment with ordering relationships.** Add `auditDocs` from section 4. Compare `./gradlew -q auditDocs` with `./gradlew -q auditDocs prepareDocs`. Explain why the first command does not invoke `prepareDocs` despite `mustRunAfter`.

**Exercise 3 — Test skipping work.** Run `./gradlew writeBanner` twice with the same `banner` value and `destination` path. Observe the task status. Then modify `banner` and run again; explain why changing the input causes the task to regenerate the file.

**Self-check questions:**

1. Which part of a build script creates the task model, and which part executes task actions?
2. Why are `dependsOn` and `mustRunAfter` not interchangeable?
3. Can a task be in the task graph yet not execute its action during that run?
4. When should you write an individual task, a task class, or a shared plugin?
5. For Gradle to reliably skip repeated work, what must a task describe?

**Takeaway:** Declarative builds help Gradle understand **goals and configuration**; the task graph tells Gradle **which tasks to select and their ordering constraints**; programmable extensibility lets projects describe **how to execute specialized work**. Combining all three properly produces builds that are readable, reusable, avoid redundant work, and are easy to verify.