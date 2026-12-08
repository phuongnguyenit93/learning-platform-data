# Project Paths and Running Tasks Across All or Individual Modules in Gradle

## 1. Goal: Select the Right Project, Select the Right Task

When a Gradle build contains multiple modules, the command `./gradlew build` can build the entire project tree, whereas `./gradlew :app:build` requests only the build of a single module, and `./gradlew :build` selects only the `build` task in the **root project**. These three commands are **not equivalent**, even though they all contain the word `build`.

Gradle distinguishes:

- **Project**: an independent configuration/build unit within the same multi-project build. Each project has its own name, build script, plugins, dependencies, tasks, and outputs.
- **Root project**: the project at the top of the hierarchy, with the special path `:`, typically containing `settings.gradle.kts`.
- **Subproject**: a child project declared with `include(...)` in Settings.
- **Project path**: an identifier for a project's position in the tree using colons, such as `:app`, `:shared`, `:services:api`.
- **Task name**: the name of a task **within a project**, such as `build`, `test`, `compileJava`.
- **Task path**: the path to **a specific task**, combining a project path and a task name, such as `:app:build` or `:services:api:test`.
- **Task selector**: a command that does not specify a full task path, such as `build` or `test`, which can select tasks with the same name across **multiple projects beneath the current context**.

This lesson covers absolute and relative paths, task selection rules from root and subprojects, how to inspect project/task graphs, how to invoke single or multiple modules, how inter-module dependencies affect which tasks execute, and inspection techniques when a Gradle command invokes the wrong task.

After this lesson, you should be able to distinguish accurately between:

~~~bash
./gradlew build
./gradlew :build
./gradlew :app:build
./gradlew :shared:test
./gradlew :app:run --args="alpha beta"
~~~

The lab uses **Java 17**, **Gradle Kotlin DSL**, and the **Gradle Wrapper**. No Groovy build scripts are required; all Java source files have specific packages/classes and locations, along with standalone `javac`/`java` commands for comparing stdout.

## 2. Project Hierarchy and Colon-Delimited Path Syntax

A multi-project build can be visualized as:

~~~text
Root project ":"
├── Project ":app"
├── Project ":shared"
└── Project ":services"
    ├── Project ":services:api"
    └── Project ":services:worker"
~~~

**Project path rules:**

| Notation | Meaning |
| --- | --- |
| `:` | Root project, not a directory name. |
| `:app` | Subproject named `app` directly under root. |
| `:shared` | Subproject `shared` directly under root. |
| `:services:api` | Subproject `api` under project `services`. |
| `:services:worker` | Subproject `worker` under `services`. |
| `:app:test` | Task `test` **inside** project `:app`. |
| `:services:api:build` | Task `build` **inside** nested project `:services:api`. |

The leading `:` in a path indicates **starting from root**. Subsequent segments are separated by `:`. **The root project path does not include the root project name.** For example, if `rootProject.name = "learning-platform"`, the proper path to `app` is still `:app`, **not** `:learning-platform:app`.

### Project paths are NOT filesystem paths

Project `:services:api` is typically mapped by default to directory `services/api`, though Gradle allows Settings to change `projectDir`. Therefore:

- `:services:api` is a **logical identifier in Gradle**.
- `services/api` is a **filesystem location** (by default).
- `services/api/build.gradle.kts` is the project's **build script file**.
- `:services:api:test` is a **task path**, not a file path on disk.

Do not use forward slashes `/` to separate projects in a task selector like `:services/api:test`. That is not standard task path syntax.

## 3. Project Paths Are Created in `settings.gradle.kts`

Example Settings:

~~~kotlin
rootProject.name = "shop-platform"

include("app", "shared", "services:api", "services:worker")
~~~

Gradle learns about `:app`, `:shared`, `:services:api`, and `:services:worker` from `include`. Project `:services` is an intermediate node in the hierarchy, with a corresponding directory under standard mapping.

With Gradle 9+, included project directories must exist and be writable. When using nested paths, make sure both intermediate paths and project directories are valid. Do not merely declare a path and expect Gradle to automatically generate the entire project and required Java sources.

### Inspecting the structure with the `projects` task

~~~bash
./gradlew projects
./gradlew -q projects
~~~

This command displays the project hierarchy and, in newer Gradle versions, may include project location details. Do not try to compare the exact full stdout format across Gradle versions.

When unsure whether a project has `:billing` or `:payments:billing`, **run `projects` first** before invoking tasks. This is the fastest way to avoid wrong project paths.

### Changing the project directory does not change the project path

An alternative configuration example:

~~~kotlin
rootProject.name = "shop-platform"
include("app", "shared")

project(":app").projectDir = file("applications/console")
~~~

The Gradle project is still named `:app`, but its build script and sources now live under `applications/console` if the project directory is configured properly. From root, the command remains:

~~~bash
./gradlew :app:build
~~~

**Do not** change it to `./gradlew :applications:console:build` simply because the app's physical directory is named that way. Do not mix this `projectDir` example into the section 4 lab without moving the app files: it is an **alternative mapping option**.

## 4. Complete Java 17 Lab: Root, `:shared`, and `:app`

We will build a project with three projects:
- Root `:`: holds Settings, and applies the Base plugin to create lifecycle tasks `:build`, `:check`, `:clean`. Root has no Java sources.
- `:shared`: a Java library providing a greeting method.
- `:app`: uses the Java Application plugin, depends on project `:shared`, and prints results to stdout.

Both subprojects have JUnit tests so you can observe the difference between `test` (multi-project task selector), `:shared:test`, and `:app:test`.

### 4.1. Directory structure

~~~text
multi-project-paths/
├── settings.gradle.kts
├── build.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
├── shared/
│   ├── build.gradle.kts
│   └── src/
│       ├── main/java/example/shared/Greeting.java
│       └── test/java/example/shared/GreetingTest.java
└── app/
    ├── build.gradle.kts
    └── src/
        ├── main/java/example/app/App.java
        └── test/java/example/app/AppTest.java
~~~

Requirements: working Gradle Wrapper, JDK 17 installed or toolchain provisioned, Maven Central reachable if JUnit is not cached. The JUnit versions in the example are **specific pins for the lab**, not implicitly the latest versions.

### 4.2. `settings.gradle.kts`

~~~kotlin
rootProject.name = "multi-project-paths"
include("shared", "app")
~~~

The root project path is always `:`. The two subprojects have paths `:shared` and `:app`. The order in `include(...)` does not dictate task execution order when a dependency graph exists; Gradle determines execution order via task dependencies and rules.

### 4.3. Root `build.gradle.kts`

~~~kotlin
plugins {
    base
}
~~~

The Base plugin creates lifecycle tasks, including `assemble`, `check`, `build`, and `clean` at root. Root does **not** apply `java`/`application`, since it has no Java sources. Notably, root `:build` is only the lifecycle task of **root**; it does not automatically depend on `:app:build` or `:shared:build` merely because `include` is present.

This is intentional so you can test:

~~~bash
./gradlew :build
./gradlew build
~~~

The first command only **selects** `:build`; the second is a selector from root that also selects `build` tasks in subprojects that have this task.

### 4.4. `shared/build.gradle.kts`

~~~kotlin
plugins {
    `java-library`
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    testImplementation(platform("org.junit:junit-bom:5.11.4"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.test {
    useJUnitPlatform()
}
~~~

`java-library` creates `compileJava`, `jar`, `test`, and `build` for `:shared`, along with `api`/`implementation` configurations for the library. JUnit dependencies are needed only for tests; main Java sources have no external libraries.

### 4.5. `shared/src/main/java/example/shared/Greeting.java`

~~~java
package example.shared;

public final class Greeting {
    private Greeting() {
    }

    public static String message() {
        return "Hello from shared";
    }
}
~~~

The `message()` method is the production API that the app will use. With Java 17, the code compiles independently.

### 4.6. `shared/src/test/java/example/shared/GreetingTest.java`

~~~java
package example.shared;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class GreetingTest {
    @Test
    void returnsExpectedMessage() {
        assertEquals("Hello from shared", Greeting.message());
    }
}
~~~

When `:shared:test` runs, the test verifies the implementation of `:shared`. Gradle/JUnit do not necessarily print each test name to the terminal; check the HTML report or enable test logging if you want detailed observation.

### 4.7. `app/build.gradle.kts`

~~~kotlin
plugins {
    application
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

application {
    mainClass.set("example.app.App")
}

dependencies {
    implementation(project(":shared"))

    testImplementation(platform("org.junit:junit-bom:5.11.4"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.test {
    useJUnitPlatform()
}
~~~

The key point to remember is:

~~~kotlin
implementation(project(":shared"))
~~~

this is a **project dependency** between `:app` and `:shared`, not a task path. It gives `:app` the appropriate compiled classes/variants/dependencies of `:shared` on its classpath, while Gradle automatically wires the tasks that produce the required artifacts.

Do not replace it with `implementation("shared")`: a plain string does not specify a Gradle project path. Nor replace it with `dependsOn(":shared:build")` assuming you then have the classpath: a task dependency only sets execution order; **it does not add the library to the compile classpath**.

### 4.8. `app/src/main/java/example/app/App.java`

~~~java
package example.app;

import example.shared.Greeting;

public final class App {
    private App() {
    }

    public static String messageLine() {
        return "APP_MESSAGE=" + Greeting.message();
    }

    public static void main(String[] args) {
        System.out.println(messageLine());
        System.out.println("ARG_COUNT=" + args.length);
    }
}
~~~

App uses the library from `:shared` via a Java import. If the `implementation(project(":shared"))` dependency is removed, `:app:compileJava` will fail to find `example.shared.Greeting`, even though `:shared` can still build on its own.

### 4.9. `app/src/test/java/example/app/AppTest.java`

~~~java
package example.app;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class AppTest {
    @Test
    void usesSharedProject() {
        assertEquals(
            "APP_MESSAGE=Hello from shared",
            App.messageLine()
        );
    }
}
~~~

The app test checks that app code can call the Java library in `:shared`. When running `:app:test`, Gradle may execute the compilation/packaging tasks needed from `:shared` first, but that does not mean it ran all of `:shared`'s tests.

## 5. Invoking Gradle from Root: Whole Tree vs. Single Module

From the `multi-project-paths` root directory, use the Gradle Wrapper:

~~~bash
./gradlew projects
./gradlew :tasks --all
./gradlew :shared:tasks --all
./gradlew :app:tasks --all
~~~

`projects` lists project paths. `:tasks` shows **root** tasks; `:shared:tasks` shows library tasks; `:app:tasks` shows app tasks. If a task was not created on a particular project, you cannot invoke it using that project's path.

### 5.1. Build the entire project tree

~~~bash
./gradlew build
~~~

From root, this is a **task selector without a leading `:`**, so Gradle selects tasks named `build` in the current project (root) and subprojects beneath it that have that task. In the lab, these are `:build`, `:shared:build`, and `:app:build`.

Gradle also runs the **prerequisites** of the selected tasks: compilation, tests, JARs, dependency resolution, etc. Exact ordering follows the graph, not simply the order subprojects are listed in Settings. If a task is already `UP-TO-DATE` or `FROM-CACHE`, its actions may not run this time.

**Do not interpret `./gradlew build` from root as "a single root task that calls every child build".** It is a **task selector** picking multiple tasks by name; the mechanism differs from `:build`.

### 5.2. Request only root `build`

~~~bash
./gradlew :build
~~~

The leading `:` specifies the absolute task path of **root**. In the lab, root only has the Base plugin, so `:build` does not automatically run Java tests/compilation in the two subprojects.

If you later write:

~~~kotlin
tasks.named("build") {
    dependsOn(":app:build", ":shared:build")
}
~~~

in the root build script, then `:build` **will** pull in the child tasks through explicitly configured dependencies. Thus, “`:build` selects only the root task” must be understood as **the task directly selected by the user**, while Gradle can still run dependencies of the root task if you declare them. That distinction is crucial to avoid confusion in real projects.

### 5.3. Build only the library

~~~bash
./gradlew :shared:build
~~~

The command only **directly selects** task `build` in project `:shared`. It runs `:shared`'s compilation/tests/archive and prerequisites without automatically selecting `:app:build`.

If you need to build the library JAR without running all unit tests, use:

~~~bash
./gradlew :shared:jar
~~~

Task `jar` pulls in the needed compilation/resources tasks, but does not run `:shared:test` by default.

### 5.4. Build only the application

~~~bash
./gradlew :app:build
~~~

The command selects only `:app:build`, though **that does not mean only tasks prefixed with `:app:` run**. Because app depends on `project(":shared")`, Gradle may need to run certain `:shared` tasks to provide compiled classes/JARs for `:app`.

However, `:app:build` **is not automatically equivalent to a full `:shared:build`**: shared tests might not run just because app uses the shared artifact. When you want to guarantee both shared and app are tested, invoke `./gradlew build` from root or explicitly select `:shared:test` and `:app:test`.

### 5.5. Run the application and inspect stdout

~~~bash
./gradlew -q :app:run --args="alpha beta"
~~~

The Gradle Application plugin adds `:app:run`. Since the app Java code reads args, stdout **printed by `App.main`** is:

~~~text
APP_MESSAGE=Hello from shared
ARG_COUNT=2
~~~

On Windows PowerShell:

~~~powershell
.\gradlew.bat -q :app:run --args="alpha beta"
~~~

The output from Java main matches those two lines. Gradle/daemon/network messages may vary by environment; do not claim the entire terminal output is only two lines when warnings or extra logging appear.

### 5.6. Run tests for all or individual modules

~~~bash
# Selector from root: runs test tasks of projects that have a test task.
./gradlew test

# Test only the shared module.
./gradlew :shared:test

# Test only the app module (may pull shared compile/artifact tasks).
./gradlew :app:test

# Explicitly select both test tasks.
./gradlew :shared:test :app:test
~~~

In the lab, root **only** has the Base plugin, so root **has no `test` task**. Consequently:

~~~bash
./gradlew :test
~~~

reports that task `:test` does not exist, even though `./gradlew test` succeeds via `:shared:test` and `:app:test`. This clearly illustrates the difference between a **task selector** and a **fully qualified task path**.

## 6. Key Rule: `build` Without a Leading Colon Is a Task Selector

Gradle documentation states that **when invoking a task name without a project path from root**, Gradle looks for tasks with the same name in the current project and its subprojects.

| Run from Root | Project/Task Directly Selected | Notes |
| --- | --- | --- |
| `./gradlew build` | `build` at root and subprojects with this task. | Prerequisites may pull in other tasks. |
| `./gradlew :build` | Selects only root `:build`. | Root task may have explicit dependencies. |
| `./gradlew test` | `test` in projects with this task. | No root `:test` in the lab. |
| `./gradlew :app:test` | Selects only `:app:test`. | May pull shared compilation. |
| `./gradlew :shared:jar` | Selects only `:shared:jar`. | Builds library artifact, does not require shared tests. |
| `./gradlew :app:run` | Selects only `:app:run`. | Uses the Application plugin. |
| `./gradlew clean` | `clean` across projects in the tree with this task. | Not the same as root-only clean. |
| `./gradlew :clean` | Root `:clean` only. | May lack clean task if root does not apply Base. |
| `./gradlew :app:clean` | Cleans only app outputs. | Does not automatically delete shared outputs. |

**One exception to task selectors:** **help/reporting** tasks such as `help` and `dependencies` are handled specially by Gradle, usually running only on the invoked project so they do not print duplicate info from every subproject. Do not run `./gradlew dependencies` from root and assume you have inspected the `runtimeClasspath` of all modules.

Correct example when inspecting app dependencies:

~~~bash
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew :app:dependencyInsight --configuration runtimeClasspath --dependency shared
~~~

In this lesson's Java example, `implementation(project(":shared"))` puts a project dependency to shared in app's `runtimeClasspath`; to analyze it accurately, read the actual `dependencies` output. Gradle selection reasons in `dependencyInsight` depend on the graph and do not have a fixed transcript.

### Why are task selectors useful?

When every subproject has `test`, `./gradlew test` is very convenient for testing the whole tree. Yet that convenience backfires if you only want to test one module: an unqualified command may run slowly, require extra environments, or fail due to an unrelated module.

**Use a full task path when you want explicit scope control.**

## 7. Relative Paths and Current Working Directory

Gradle has a notion of **current project context** based on the working directory where it is invoked, combined with the project hierarchy in Settings. From root, these two commands are normally equivalent:

~~~bash
./gradlew :app:build
./gradlew app:build
~~~

From root, `app:build` has a project path relative to root; `:app:build` is an **absolute** path. In CI scripts, prefer the leading `:` for clarity and resilience if the command is run from another subdirectory.

### Running the Wrapper from the `app` directory

Linux/macOS:

~~~bash
cd app
../gradlew build
../gradlew test
../gradlew run --args="alpha beta"
~~~

Because the current context is project `:app`, bare task-name commands apply to that project (and its descendants if any), **not** scanning siblings like `:shared` to pick `:shared:test`. Still, app's project dependencies can pull required tasks from shared.

To be certain which project is selected regardless of your current directory, use an absolute task path:

~~~bash
../gradlew :shared:build
../gradlew :app:run --args="alpha beta"
~~~

On Windows PowerShell, if inside the `app` directory:

~~~powershell
..\gradlew.bat build
..\gradlew.bat :shared:build
..\gradlew.bat :app:run --args="alpha beta"
~~~

**Do not conflate the path to the Wrapper executable with the project path.** `../gradlew` is merely a shell file in the parent directory; Gradle project selection relates to Settings and current project context, not just the executable path.

### `--project-dir` / `-p`

Gradle provides `--project-dir` (short `-p`) to set the working/project directory for a Gradle invocation:

~~~bash
./gradlew -p app build
./gradlew :app:build
~~~

In a standard build with Settings at root, both commands typically select the app build in their respective contexts, but they **do not have identical semantics** in situations with different settings discovery, included builds, project directory mappings, and script paths. For reproducible CI, absolute path `:app:build` from root is usually easier to control.

### A project with descendants

If `:services` has children `:services:api` and `:services:worker`, when running from the `services` project directory:

~~~bash
../gradlew test
~~~

the `test` task selector searches inside `:services` and its descendants that have `test`, without selecting siblings `:app`/`:shared` at root. This is the **hierarchical task selection** rule of multi-project builds.

## 8. Nested Modules: `:services:api:build`

With the structure:

~~~text
shop-platform/
├── settings.gradle.kts
├── services/
│   ├── build.gradle.kts
│   ├── api/
│   │   └── build.gradle.kts
│   └── worker/
│       └── build.gradle.kts
└── shared/
    └── build.gradle.kts
~~~

Settings:

~~~kotlin
rootProject.name = "shop-platform"

include("shared", "services:api", "services:worker")
~~~

Projects are mapped by default:

~~~text
:                   -> shop-platform/
:shared             -> shop-platform/shared/
:services           -> shop-platform/services/
:services:api       -> shop-platform/services/api/
:services:worker    -> shop-platform/services/worker/
~~~

If you want `:services` to also have lifecycle tasks, place a `services/build.gradle.kts` and apply an appropriate plugin. `include("services:api")` does not automatically apply the Java plugin to `:services`; it only declares the hierarchy.

Correct invocations:

~~~bash
./gradlew :services:api:build
./gradlew :services:worker:test
./gradlew :services:api:tasks --all
./gradlew :shared:jar
~~~

Do not write `./gradlew :services:build:api`: the task name goes **last**, not wedged between project path segments.

### When changing directory mapping

~~~kotlin
include("services:api")
project(":services:api").projectDir = file("backend/http-api")
~~~

This is an **alternative option** to the default Settings in this section. The project path remains `:services:api`, even though source files live at `backend/http-api`. In Gradle 9+, ensure included project directories, including intermediate nodes like `services`, exist and are writable; if mapping intentionally, configure directories properly rather than leaving unexpected empty projects.

A project path is the build's **logical identifier API**, not something always reverse-engineered from the filesystem.

## 9. Selecting Multiple Tasks in One Command

Gradle accepts multiple task paths:

~~~bash
./gradlew :shared:build :app:build
./gradlew :shared:test :app:test
./gradlew :shared:jar :app:run --args="alpha beta"
~~~

Spaces separate task requests. Gradle merges them into **one task execution graph**, so each task/producer runs at most once per invocation according to the graph rather than duplicating work just because it appears as a prerequisite multiple times. Dependencies and ordering constraints remain in effect.

### Distinguishing command-line order from task dependencies

The command:

~~~bash
./gradlew :shared:build :app:build
~~~

helps readers see both builds are requested, but you should not assume a dependency rule like “app always waits for all shared tests” solely from writing the shared task first. Ordering guaranteed by Gradle relies on graph/task ordering rules, and Gradle may parallelize independent parts. If one task **must run after** another, model that relationship in build logic; do not rely on CLI order as a long-term design mechanism for CI.

### `clean build` from root

~~~bash
./gradlew clean build
~~~

From root, both are selectors. Matching `clean`/`build` tasks in eligible projects are selected. Gradle orders the graph so build artifacts are not deleted after being created when task/lifecycle relations are modeled properly. When you only want to clean app:

~~~bash
./gradlew :app:clean :app:build
~~~

This command does not clean `shared/build`, even though `:app:build` may need to use/rebuild shared outputs.

## 10. Project Dependencies Are Not Directly Equivalent to Task Dependencies

This is the most important point for accurately predicting **which tasks will actually execute**.

In `app/build.gradle.kts`:

~~~kotlin
dependencies {
    implementation(project(":shared"))
}
~~~

The project dependency requests `:shared`'s Java library. When Gradle resolves compile/runtime classpaths, it selects suitable **variants/artifacts** and adds the required producer tasks to the execution graph.

For example:

~~~bash
./gradlew :app:compileJava
~~~

This selects task `:app:compileJava`; depending on the Gradle version, plugins, variant model, and optimizations, the graph will also include compilation/classes/JAR tasks of `:shared` needed to supply inputs to the app compiler. **Do not hard-code an assumption that `:shared:jar` must always run in every Gradle version/configuration.**

However, **by default** neither `:shared:test` nor `:shared:build` is selected merely because app uses shared classes. App can compile successfully even though shared unit tests were not run in that invocation.

### What if you only use `dependsOn(":shared:build")`?

~~~kotlin
tasks.named("compileJava") {
    dependsOn(":shared:build")
}
~~~

This is an **anti-pattern snippet** when the goal is adding a Java library dependency. It can force building/testing shared before app compiles, yet **does not add compiled shared classes to app's Java compile classpath**. It also heavily couples app compilation to unrelated shared tests and creates cross-project task coupling.

Replace it with `implementation(project(":shared"))` so Gradle models compiler inputs properly. If you genuinely just need to invoke another task as prerequisite orchestration, `dependsOn(":shared:someTask")` is the right task graph mechanism, though it needs a specific justification.

### When needing a custom output from another project

If a module needs a generated artifact created by another module, prefer modeling an **outgoing configuration/variant/task output Provider** so the consumer receives an implicit task dependency and clear artifact metadata. Avoid hard-coding:

~~~kotlin
from("../shared/build/libs/shared.jar")
~~~

which is merely a text path that breaks if shared changes archive name, version, or target directory, and does not propagate producer relations like a provider-aware dependency.

## 11. Kotlin DSL APIs When Creating Tasks in Multi-Project Builds

Each project has its own `tasks` container. In `app/build.gradle.kts`:

~~~kotlin
tasks.register("printProjectIdentity") {
    doLast {
        println("TASK_PATH=" + path)
    }
}
~~~

Here `path` is the property of the **Task** being executed. When invoking:

~~~bash
./gradlew -q :app:printProjectIdentity
~~~

the exact stdout printed by the task is:

~~~text
TASK_PATH=:app:printProjectIdentity
~~~

If you register a task with the same name in `shared/build.gradle.kts` and invoke `:shared:printProjectIdentity`, the corresponding task path is `:shared:printProjectIdentity`. Two tasks share the **same name** but have different project paths; they are not the same task.

### `tasks.named` looks up a task in the current project

~~~kotlin
tasks.named("test") {
    // Configure the test task of this project.
}
~~~

This belongs to a project with the Java plugin; it **does not select the `test` task of every project**. In `app/build.gradle.kts`, it configures `:app:test`; in `shared/build.gradle.kts`, it configures `:shared:test`.

### Creating an aggregator task at root

If CI wants an explicit task path to run checks for selected modules, root can register:

~~~kotlin
tasks.register("verifySelectedModules") {
    group = "verification"
    description = "Checks shared and app modules"

    dependsOn(":shared:check", ":app:check")
}
~~~

This is an **extension snippet** for a root project with `:shared` and `:app`. When invoking:

~~~bash
./gradlew :verifySelectedModules
~~~

Gradle schedules `:shared:check` and `:app:check`. This is **task aggregation with explicit dependencies**, not automatic behavior of `:build` or `:check`.

Use aggregator tasks when a project group has a specific CI contract. If the goal is simply to test every module, `./gradlew test` or `./gradlew check` from root is already a convenient selector; do not create hundreds of unnecessary root aggregator tasks.

## 12. Gradle Task Matching and Abbreviation: Convenient but Easy to Misuse

The Gradle CLI supports **abbreviating task/project names** when they resolve uniquely. For example, with project `:app` and task `compileJava`, shortened forms may work:

~~~bash
./gradlew :app:compileJava
./gradlew :app:cJ
~~~

However, whether `:app:cJ` matches depends on the current set of tasks; if multiple task names match, Gradle can report an ambiguous match or require the full name.

Documentation also describes camel-case/kebab-case name matching, so a task like `compileTestJava` can be abbreviated when unambiguous. Do not hard-code abbreviations in long-lived CI scripts, because adding another plugin/task later can turn a previously valid abbreviation **ambiguous**.

### Ambiguous task names

Suppose both `:shared` and `:app` have `test`. From root:

~~~bash
./gradlew test
~~~

this is a **task selector** to run both; it does not report “ambiguous” merely because multiple projects have a `test` task. **Ambiguity** primarily arises when an abbreviated name cannot distinguish between task/project names **under name matching**. Do not confuse “selector matching multiple tasks” with “ambiguous abbreviation”.

### Use full task paths in documentation/CI

Prefer:

~~~bash
./gradlew :app:compileJava
./gradlew :app:test
./gradlew :app:run --args="alpha beta"
~~~

over abbreviations. Anyone reading logs immediately knows the exact task path, reducing the risk of invoking the wrong task when module structure changes.

## 13. Tools for Inspecting Before Running Real Tasks

When unsure which tasks a command will run, use:

~~~bash
./gradlew :app:build --dry-run
./gradlew build --dry-run
./gradlew :build --dry-run
./gradlew :shared:test --dry-run
~~~

`--dry-run` shows **which tasks are scheduled** in the graph and their planned order **without executing actions**. It is useful for verifying task selectors, project paths, and prerequisites.

**It does not prove**:
- Java sources compile successfully.
- JUnit tests pass.
- Project dependency resolution can download every artifact from repositories.
- A service/database/HTTP endpoint is actually ready.
- Task outputs after a real run have the right contents.

### `--info` when you need to see why a task ran or was skipped

~~~bash
./gradlew :app:build --info
./gradlew :app:test --rerun-tasks --info
~~~

`--info` provides extra detail on execution, resolution, and up-to-date reasons. `--rerun-tasks` forces tasks to re-execute instead of staying `UP-TO-DATE` (which can be slow). Do not enable `--rerun-tasks` on every CI build if your goal is leveraging incremental builds/caching.

### `help --task` and `tasks --all`

~~~bash
./gradlew help --task test
./gradlew :app:tasks --all
./gradlew :shared:tasks --all
~~~

`help --task test` describes the task name, type, and matching full task paths; some Gradle versions also display options/provenance. When you need to know exactly which module has `test`, `:app:tasks`/`:shared:tasks` remain very clear.

### `projects` and `properties`

~~~bash
./gradlew projects
./gradlew :app:properties
~~~

`projects` shows the hierarchy; `:app:properties` displays app project properties according to the Gradle version. Be cautious when sharing output, as properties/logs can contain environment details, paths, or sensitive information.

## 14. `--continue`, `--parallel`, and Task Selection Scope

### `--continue` does not bypass failed prerequisites

~~~bash
./gradlew test --continue
~~~

From root, `test` selects test tasks in subprojects. If `:shared:test` fails, Gradle can proceed with other tasks **that do not depend on the failed task**. It does **not** let `:app:compileJava` run if its shared compilation prerequisite failed; tasks with failed dependencies remain blocked.

`--continue` is especially useful when collecting multiple test failures in a single CI run instead of stopping at the first failing module.

### `--parallel` does not change task path meaning

~~~bash
./gradlew build --parallel
./gradlew :app:build --parallel
~~~

`--parallel` lets Gradle execute independent tasks/projects concurrently where supported/configured. It does **not** turn `:app:build` into “build every module”, bypass dependencies, or let app compile before shared inputs are ready.

If multiple modules share a port, database, output directory, or service, parallel execution can cause race conditions. Declare inputs/outputs, resource locks, or isolate environments per module. Do not use `mustRunAfter`/`shouldRunAfter` as a vague workaround for resource contention when a Shared Build Service / resource lock models it properly.

### `--exclude-task`

Gradle supports excluding a task from execution, for example:

~~~bash
./gradlew build -x test
~~~

When running the `build` selector from root, `-x test` can exclude matching test tasks. **This is not a “full tested build”**; use it intentionally (diagnostics/fast packaging) and avoid using it as default CI validation.

If the goal is skipping tests of **one** module only, do not use a global `-x test` selector and accidentally drop all tests; check how to specify a task path with the exclude option in your Gradle version and verify the graph with `--dry-run`.

## 15. Calling Sibling and Nested Project Tasks from a Subproject

Suppose you are in the `app` directory and need to build the `shared` library:

~~~bash
cd app
../gradlew :shared:build
~~~

`:shared:build` is an absolute task path within the same build, regardless of being invoked from the `app` directory. Meanwhile:

~~~bash
../gradlew build
~~~

from `app` only selects the `build` task in the context of app and its descendants (the lab has no children under app). It **does not select `:shared:build`**, even though `project(":shared")` may still pull in relevant shared producer tasks.

For nested project `:services:api`, you can always invoke from root:

~~~bash
./gradlew :services:api:build
~~~

If standing in `services/api`, the path to the Wrapper executable is typically `../../gradlew`, yet the Gradle project path remains `:services:api`. **Filesystem navigation and logical task paths are two different coordinate systems.**

### Changing `rootProject.name` does not change task namespaces

If you change:

~~~kotlin
rootProject.name = "another-name"
~~~

paths like `:app:build`/`:shared:test` do not change with the root name; they still reference the same project names in Settings. If you change a **subproject name** or project inclusion path, task paths containing that subproject name change and CI scripts must be updated.

## 16. From the `build` Selector to CI Pipelines

A pipeline may need three levels of scope:

| Need | Suggested Command | Why |
| --- | --- | --- |
| All modules in the build | `./gradlew build` from root. | Selector picks all `build` tasks in the hierarchy. |
| All modules, tests only | `./gradlew test` from root. | Selector picks `test` tasks. |
| Build app and prerequisites only | `./gradlew :app:build`. | Selects app build; dependency graph fetches needed shared artifacts. |
| Compile app only | `./gradlew :app:compileJava`. | Does not require full app/shared tests. |
| Test library only | `./gradlew :shared:test`. | Clear scope. |
| Run demo application | `./gradlew :app:run --args="alpha beta"`. | App's Application plugin. |
| Root-only lifecycle | `./gradlew :build`. | Does not select child builds unless root has aggregator dependencies. |
| Inspect graph without executing | `./gradlew build --dry-run`. | Reviews selector/graph before running. |
| Read project hierarchy | `./gradlew projects`. | Verifies names and nested paths. |
| Collect multiple independent failures | `./gradlew test --continue`. | Continues tasks that do not depend on failures. |

**Do not look only at a CI job named “Build All” and assume it runs `./gradlew build`.** Read the actual task paths invoked. A CI job invoking only `:app:build` may finish app without running the library's own tests unless a separate dependency/lifecycle policy exists.

### Avoid overusing root `subprojects { ... }`

You may see:

~~~kotlin
subprojects {
    apply(plugin = "java")
}
~~~

This cross-applies the Java plugin to every subproject, which can create unnecessary tasks, obscure configuration origins, and make build logic hard to maintain. With many modules, it is usually better to declare appropriate `plugins` per subproject or use convention plugins in an included build.

Notably, root `plugins { java }` does **not** mean every subproject gets the Java plugin. Root plugin application and child plugin application are independent.

## 17. Multi-Project Build vs. Composite Build (`includeBuild`)

Two Settings calls have different purposes:

~~~kotlin
include("app", "shared")
~~~

and:

~~~kotlin
includeBuild("build-logic")
~~~

- `include(...)` adds **subprojects belonging to the same multi-project build**, addressed by project paths like `:app`.
- `includeBuild(...)` adds **another Gradle build** into a composite build, with its own Settings/project/task model; it is commonly used for build logic or dependency substitution.
- Do not assume every project in an included build is a subproject of the main root build.
- Task path syntax for included builds may include build identity/qualified paths; check `./gradlew projects` and the composite builds docs for your Gradle version.
- When invoking a task in an included build, verify the real namespace rather than taking the directory name and assuming `:build-logic:build` always equates to a subproject build.

This lesson focuses on **multi-project builds** using `include(...)`. Composite builds require understanding build identity and dependency substitution to avoid calling the wrong tasks when module names overlap.

## 18. Lab Java Sources: Independent Verification with `javac` and `java`

When a Gradle build fails, you can check whether simple Java code has syntax errors. From root, Linux/macOS:

~~~bash
mkdir -p build/manual/shared
mkdir -p build/manual/app

javac -encoding UTF-8 -d build/manual/shared \
    shared/src/main/java/example/shared/Greeting.java

javac -encoding UTF-8 \
    -cp build/manual/shared \
    -d build/manual/app \
    app/src/main/java/example/app/App.java

java -cp build/manual/shared:build/manual/app \
    example.app.App alpha beta
~~~

Exact stdout:

~~~text
APP_MESSAGE=Hello from shared
ARG_COUNT=2
~~~

On Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force build/manual/shared | Out-Null
New-Item -ItemType Directory -Force build/manual/app | Out-Null

javac -encoding UTF-8 -d build/manual/shared shared/src/main/java/example/shared/Greeting.java
javac -encoding UTF-8 -cp build/manual/shared -d build/manual/app app/src/main/java/example/app/App.java

java -cp "build/manual/shared;build/manual/app" example.app.App alpha beta
~~~

**Important note:** the classpath separator on Linux/macOS is `:`, while on Windows it is `;`. The `:` in a **Java classpath** does **not** mean the same thing as the `:` in a Gradle project/task path.

These commands verify that Java sources and Java classpaths work. They do **not prove** Settings `include(...)`, Gradle project dependencies, Gradle task selection, or JUnit configuration are correct. Those must be checked with Wrapper commands from section 5.

## 19. Common Errors

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| `Task 'build' not found in root project` | Root lacks a `build` lifecycle task or `:build` was called instead of a selector. | Apply Base plugin at root if a root task is needed; use `./gradlew build` from root to select child tasks. |
| `./gradlew :test` reports missing task | Root does not apply the Java plugin. | Use `./gradlew test` or `:app:test`/`:shared:test`. |
| Running `./gradlew build` builds too many modules | Bare task name from root selects the whole hierarchy. | Use the full path `:app:build`. |
| `:app:build` still runs tasks from shared | `implementation(project(":shared"))` pulls artifact producer tasks. | Expected; inspect the task graph with `--dry-run`. |
| `:app:build` does not run shared unit tests | A project dependency does not require full `:shared:build`. | Select `:shared:test` or invoke root `build`/`test`. |
| `:shared:test` runs without app tests | Only the shared test was selected. | Invoke `:app:test` or root `test`. |
| `Project with path ':x' could not be found` | Settings omitted `x` or the path is wrong/nested. | Run `./gradlew projects` and fix `include(...)`. |
| `:services:api:build` not found | Nested path/project mapping is wrong or module lacks `build` task. | Check hierarchy and `:services:api:tasks`. |
| `Unresolved reference` in Kotlin DSL | Missing plugin/accessor or code placed in the wrong project script. | Check plugins in the right module. |
| Java app cannot import `Greeting` | App lacks `implementation(project(":shared"))`. | Declare a project dependency instead of a task dependency. |
| `dependencies` at root misses app runtime classpath | Reporting task selectors usually run only on the current project. | `:app:dependencies --configuration runtimeClasspath`. |
| Abbreviated task like `:app:cJ` suddenly ambiguous | A new task/project matches the abbreviation too. | Use full names. |
| `--dry-run` shows graph but real build fails | Dry-run does not execute compile/tests/dependency resolution. | Run the real task with `--info --stacktrace`. |
| `./gradlew :app:clean` does not delete shared outputs | Clean task is scoped to one project. | Invoke shared clean separately if needed. |
| CI calls `:build` but sees only root Base tasks | Root-only task path with no aggregator. | Use selector `build` or explicit aggregator dependencies. |
| CI skips tests due to `-x test` | Test task exclusion was passed. | Remove exclusion or define a clear CI build/test policy. |
| Parallel build contends on ports/outputs | Multiple projects share unlocked resources. | Isolate resources or use resource coordination. |
| `java -cp` uses wrong separator on Windows | Java classpath separator differs by OS. | Windows `;`, Linux/macOS `:`. |
| Directory changed but old task path still works/fails | `projectDir` changed while project name/Settings differed. | Use logical project paths from `projects`. |
| Gradle 9 reports missing project directory | `include(...)` points to a non-existent/non-writable directory. | Create the right directory or fix Settings mapping. |
| Plugin at root yet child lacks `build` | Plugin application is scoped per Project. | Apply Java/Base plugin to the right subproject. |

## 20. Safe Task Path Checklist

- [ ] Read `settings.gradle.kts` and list actual project paths.
- [ ] Run `./gradlew projects` before writing CI scripts with nested paths.
- [ ] Distinguish root path `:`, project path `:app`, and task path `:app:build`.
- [ ] Never include the root project name as a path segment.
- [ ] Never use filesystem slashes instead of `:` for Gradle tasks.
- [ ] Understand that task selector `build` from root can select all subprojects.
- [ ] Understand that `:build` selects only the root task; prerequisites may pull in additional tasks.
- [ ] When targeting a single module, use a full task path with a leading `:`.
- [ ] Never confuse a Gradle task dependency with a Java project dependency/classpath.
- [ ] Verify `implementation(project(":shared"))` before using shared classes.
- [ ] Understand `:app:build` may pull shared compile/artifact tasks, but not shared tests.
- [ ] Use `:module:tasks --all` and `help --task` to find real task names.
- [ ] Use `--dry-run` to inspect the graph before running slow or risky actions.
- [ ] Use `--info`/`--stacktrace` to investigate actual errors.
- [ ] Never use ambiguous name abbreviations in CI.
- [ ] Remember the exception for `help`/`dependencies` task selectors.
- [ ] Use `--continue` only to run independent tasks after a failure, not to bypass prerequisites.
- [ ] Use `--parallel` when outputs/resources across modules are safe.
- [ ] Never accidentally drop all tests with `-x test`.
- [ ] With custom `projectDir`, distinguish logical paths from physical directories.
- [ ] With included builds, distinguish `includeBuild` from `include`.
- [ ] Test the program with `:app:run` and verify Java 17 output independently.

## 21. Self-Check Questions

1. **What is the root project path?** `:`, without `rootProject.name`.
2. **How does `:app` differ from `:app:build`?** One is a project path; the other is a task path.
3. **What does `./gradlew build` from root run?** Selects `build` tasks of root and subprojects with that task, then runs prerequisites.
4. **Does `./gradlew :build` from root automatically select `:app:build`?** No, unless the root task has explicitly defined dependencies.
5. **Can `./gradlew :app:build` run shared tasks?** Yes, if app has a project dependency on shared or other prerequisites.
6. **Does `:app:build` force `:shared:test` to run?** Not automatically just from `implementation(project(":shared"))`.
7. **How does `./gradlew test` differ from `./gradlew :test`?** Hierarchy selector versus root-only test task path.
8. **Why does `:test` not exist in the lab?** Root applies only the Base plugin, not Java.
9. **How do you run only the Java library JAR task?** `./gradlew :shared:jar`.
10. **How do you run the app main with two arguments?** `./gradlew :app:run --args="alpha beta"`.
11. **What is needed for the Java app to import a class from shared?** `implementation(project(":shared"))`.
12. **Does `dependsOn(":shared:build")` alone put shared classes on the compile classpath?** No.
13. **What logical path does `include("services:api")` create?** `:services:api`.
14. **Does changing app's `projectDir` change `:app:build`?** No, as long as the project path/name stay the same.
15. **Does running `../gradlew build` from the app directory automatically test shared?** It does not select sibling shared tests; it may only run shared producer tasks needed by app.
16. **What is `--dry-run` used for?** Viewing scheduled tasks without executing actions.
17. **Does `--parallel` change task path scope?** No, it only affects how independent tasks execute.
18. **Does `--continue` run a task that depends on a failed prerequisite?** No; it only continues eligible tasks.
19. **Are name abbreviations always safe for CI?** No, they can become ambiguous after adding tasks/plugins.
20. **Does `includeBuild("build-logic")` create `:build-logic` like a normal subproject?** No; it is an included build with its own identity/Settings.
21. **Why prefer full task paths?** To avoid invoking the wrong module and make CI/logs easy to read.
22. **In `java -cp a:b`, does `:` mean project path?** No, that is the Java classpath separator on Unix.
23. **Do unprefixed `help`/`dependencies` tasks report for all modules?** Do not assume so; Gradle handles report selectors specially, usually targeting only the current project.
24. **Why can `:app:test` run `:shared:compileJava`?** The project dependency/selected variants require the shared compiled artifact.
25. **How do you explicitly test both app and shared in CI?** Invoke root `test` or `:shared:test :app:test`.

## 22. Official Gradle Documentation

- [Gradle — Structuring Multi-Project Builds](https://docs.gradle.org/current/userguide/intro_multi_project_builds.html): project hierarchy, project paths, task selectors, and fully qualified task names.
- [Gradle — Multi-Project Builds](https://docs.gradle.org/current/userguide/multi_project_builds.html): `settings.include`, ProjectDescriptor, project dependencies, directory mapping, and the Gradle 9 project directory rule.
- [Gradle — Command-Line Interface](https://docs.gradle.org/current/userguide/gradle_command_line.html): command syntax, task paths, task selectors from subprojects, name abbreviations, `--continue`.
- [Gradle — Command-Line Interface Basics](https://docs.gradle.org/current/userguide/command_line_interface_basics.html): task names, options, colon syntax.
- [Gradle — Declaring Dependencies Between Subprojects](https://docs.gradle.org/current/userguide/declaring_dependencies_between_subprojects.html): `implementation(project(":shared"))`, variant-aware project dependencies, producer tasks.
- [Gradle — Structuring and Organizing Gradle Projects](https://docs.gradle.org/current/userguide/organizing_gradle_projects.html): root/subprojects and the `projects` task.
- [Gradle — Build Lifecycle](https://docs.gradle.org/current/userguide/build_lifecycle.html): initialization, configuration, execution, and the task graph.
- [Gradle — Controlling Task Execution](https://docs.gradle.org/current/userguide/controlling_task_execution.html): `dependsOn`, `mustRunAfter`, `shouldRunAfter`, and prerequisites.
- [Gradle — Task Configuration Avoidance](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html): `tasks.register`, `tasks.named`, TaskProvider.
- [Gradle — Base Plugin](https://docs.gradle.org/current/userguide/base_plugin.html): root lifecycle tasks `assemble`, `check`, `build`, `clean`.
- [Gradle — Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html): `java-library`, `api`, and `implementation`.
- [Gradle — Application Plugin](https://docs.gradle.org/current/userguide/application_plugin.html): `run`, `--args`, `mainClass`.
- [Gradle — Composite Builds](https://docs.gradle.org/current/userguide/composite_builds.html): distinguishing included builds from multi-project builds.