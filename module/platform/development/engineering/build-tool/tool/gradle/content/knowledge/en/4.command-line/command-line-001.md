# Gradle Wrapper Command Syntax and Invoking One or More Tasks

## 1. Objective: Run the Right Task with the Project's Exact Gradle Version

Gradle works through **tasks**: each task represents a unit of work such as compiling, testing, packaging, deleting build outputs, or a custom operation. When working in a project that already has a Gradle Wrapper, prefer invoking tasks using the project's Wrapper script. The Wrapper selects the Gradle distribution declared in `gradle/wrapper/gradle-wrapper.properties`, ensuring that team members' terminals and CI use the same build tool version.

This lesson focuses on **command syntax**: how to run a single task, multiple tasks in the same command, specify the exact project containing the task, set options, and interpret execution results.

Prerequisites: the project already has `gradlew`, `gradlew.bat`, `gradle/wrapper/gradle-wrapper.jar`, `gradle/wrapper/gradle-wrapper.properties`, and the machine has a Java version compatible with the project's Gradle version. You do not need to install Gradle globally to run the Wrapper; the first run may require network access to download the selected Gradle distribution.

## 2. Wrapper Commands on Linux, macOS, and Windows

Run from the project's root directory. The executable file name depends on the shell:

| OS / Shell | Example running the `help` task | Notes |
| --- | --- | --- |
| Linux or macOS, Bash/Zsh terminal | `./gradlew help` | `./` specifies the script in the current directory; the script usually needs execute permission |
| Windows Command Prompt | `gradlew.bat help` | Calls the batch file in the current directory |
| Windows PowerShell | `.\gradlew.bat help` | `.\` is the relative path to the file in the current directory |

The two scripts are **two entry points to the same Wrapper**, not two different build systems. For consistency in examples, the following sections use `./gradlew`; on Windows, replace it with `.\gradlew.bat` in PowerShell or `gradlew.bat` in Command Prompt.

Opening examples:

```bash
# Linux/macOS, at the project root directory
./gradlew --version
./gradlew help
./gradlew tasks
```

- `--version` shows the Gradle version actually launched by the Wrapper.
- `help` invokes the task that provides information about Gradle.
- `tasks` lists the tasks published for the build in the current context.

Note: the `$` sign that occasionally appears in documentation is a **prompt symbol**, not part of what you type. The actual command starts with `./gradlew` or the corresponding Windows script.

## 3. General Structure of a Command

General form, viewed from a Unix terminal:

```text
./gradlew [Gradle-options] [task-1] [task-1-specific-options] [task-2] [task-2-specific-options] ...
```

Where:

- `./gradlew`: starts Gradle according to the Wrapper configuration.
- `task-1`, `task-2`: task names or paths, such as `build`, `clean`, `test`, `:app:build`.
- **Tasks are separated by spaces**, not joined by commas; a single Wrapper invocation can accept multiple tasks.
- **Global Gradle options** such as `--info`, `--stacktrace`, and `--dry-run` can generally appear before or after task names.
- **Task-specific options** must be placed immediately after the task to which they apply; not every task has its own options.

Valid syntax examples:

```bash
./gradlew build
./gradlew clean build
./gradlew --info build
./gradlew build --info
./gradlew --console=plain clean build
```

`--console=plain` requests a readable log format in terminals/CI; `--info` displays additional processing information. Options that take values can usually be written as `--console plain` or `--console=plain`; using the `=` form makes it explicit.

If **no task name is provided**, Gradle may run the default tasks configured for the build. To keep commands clear and reproducible across a team, specify explicit task names when you want a deterministic result.

## 4. How to Invoke a Single Task

Common examples when the project has applied the appropriate plugins:

```bash
./gradlew build
./gradlew test
./gradlew clean
./gradlew :help
```

| Command | Meaning |
| --- | --- |
| `./gradlew build` | Requests execution of the `build` task/selector in the current project context; typically the build lifecycle, though it only exists if provided by a plugin or configuration |
| `./gradlew test` | Requests execution of the `test` task/selector; typically runs tests in a Java project |
| `./gradlew clean` | Requests the `clean` task/selector; typically deletes generated build outputs |
| `./gradlew :help` | Invokes the exact `help` task on the root project; the `:` symbol denotes the root of the build |

**Requesting one task does not mean only one task is executed.** If the `build` task declares dependencies on other tasks, Gradle executes all required dependent tasks as well. Gradle constructs a **task graph** and then schedules execution of the tasks in the graph; the order and whether actions actually run are determined by dependencies, ordering rules, up-to-date state, caching, and build options.

Tasks can also be registered individually in Kotlin DSL or Groovy DSL; do not assume every project has `build`, `test`, or any particular custom task. Check with `./gradlew tasks` or `./gradlew help --task <task-name>`.

## 5. Running Multiple Tasks in a Single Wrapper Invocation

Write **task names consecutively, separated by spaces**:

```bash
# Typically deletes old outputs, then performs the build lifecycle
./gradlew clean build

# Requests both packaging and verification, if those tasks exist
./gradlew assemble check

# Requests two tasks on the same line
./gradlew test jacocoTestReport
```

The last example only runs if the build configures a `jacocoTestReport` task, typically provided by the JaCoCo plugin. Similarly, `assemble` and `check` are common lifecycle tasks in builds with suitable plugins, not default tasks in every empty build.

**Difference between multiple tasks in one invocation and multiple separate invocations:**

- `./gradlew clean build` creates a single Gradle startup and a single task graph containing the requested tasks along with their dependencies.
- Running `./gradlew clean` and then `./gradlew build` is two separate Gradle invocations, each with its own startup/configuration step and its own task graph.
- Within a single task graph, a given task is scheduled to execute **at most once** in that invocation, even if multiple requested tasks depend on it.

The order on the command line expresses intent, and Gradle respects the safety of that order—for example, `clean build` is understood as cleaning before generating new outputs. However, **do not infer that all dependencies of the first task always complete before any task of the second task starts**: Gradle may order execution according to the dependency graph and process tasks in parallel when permitted. When work requires a strict causal relationship, declare `dependsOn` or an appropriate ordering rule in the build script.

**Do not use** `./gradlew clean,build`: Gradle does not accept commas as task separators. Likewise, `&&` is shell syntax to chain **two separate commands**, not Gradle syntax for listing multiple tasks.

## 6. Runnable Example: Three Tasks with Explicit Dependencies

In a project that already has a Wrapper, you can create a minimal `build.gradle.kts` as follows, or add it to a practice project's build script without colliding task names:

```kotlin
// build.gradle.kts
tasks.register("prepareDemo") {
    doLast {
        println("prepare")
    }
}

tasks.register("compileDemo") {
    dependsOn("prepareDemo")
    doLast {
        println("compile")
    }
}

tasks.register("packageDemo") {
    dependsOn("compileDemo")
    doLast {
        println("package")
    }
}
```

Here, `dependsOn` creates the dependency chain `prepareDemo → compileDemo → packageDemo`. `doLast` declares the task's action. The names containing "compile" and "package" in the example are purely **illustrative task names**; they do not automatically compile Java code or create a JAR.

Run **a single target task**:

```bash
./gradlew -q packageDemo
```

Lines printed by the tasks:

```text
prepare
compile
package
```

Even though you only typed `packageDemo`, Gradle still runs `compileDemo` and `prepareDemo` on which it depends. The `-q` (quiet) option reduces Gradle logging to make `println` output easier to observe.

Run **two target tasks** in the same invocation:

```bash
./gradlew -q compileDemo packageDemo
```

The output printed by the tasks **is still**:

```text
prepare
compile
package
```

`compileDemo` does not print twice: it is already in the task graph and is not re-run when `packageDemo` also depends on it. You can inspect the planned graph with `./gradlew compileDemo packageDemo --dry-run` without executing the `doLast` actions.

This example illustrates three exact points: task names are the names registered in the build script; dependent tasks are automatically included in the graph; listing multiple tasks on the CLI does not cause a shared task to repeat within the same invocation.

## 7. Specifying Tasks in a Multi-Module Project

A multi-project build can contain a root project and subprojects such as `app`, `library`, or `services:api`. Full task paths use colons `:` to separate levels:

```text
:app:build
:library:test
:services:api:check
```

When located in the **root project** directory, use the following commands:

```bash
# The build task only in project :app
./gradlew :app:build

# The test task only in project :library
./gradlew :library:test

# Two specific tasks in two different projects, in the same invocation
./gradlew :app:build :library:test

# The root project task, when root has a test task
./gradlew :test
```

Omitting the leading `:` can also be valid when invoked from root, such as `./gradlew app:build`; the `:app:build` form is clearer in documentation or CI.

**Distinguishing bare names from absolute paths:**

- `./gradlew :app:test`: selects the `test` task of project `:app`, along with its required dependencies.
- `./gradlew :test`: selects the `test` task on the **root project**, if that task exists.
- `./gradlew test`: is a name-based task selector. When invoked at the root of a multi-project build, it can run the `test` task in all subprojects that have that task, rather than necessarily only on root.

Some reporting tasks such as `help` or `dependencies` have special project-selection mechanics. Therefore, to know the exact effect of a command in a multi-module build, inspect `./gradlew projects`, `./gradlew tasks --all`, and use explicit task paths instead of guessing.

If you are inside the `app/` directory, you can run `../gradlew test` on Unix; when you need to avoid ambiguity, use `../gradlew :app:test`. Note that your current working directory and the path to the Wrapper script are two separate concerns.

## 8. Useful Options When Running One or More Tasks

| Option | Effect | Example |
| --- | --- | --- |
| `-m` or `--dry-run` | Displays which tasks will be scheduled; skips task actions | `./gradlew clean build --dry-run` |
| `--info` | Expands execution logging | `./gradlew test --info` |
| `--stacktrace` | Shows the stack trace when a Gradle error occurs | `./gradlew build --stacktrace` |
| `--console=plain` | Uses plain output, convenient for CI logs | `./gradlew build --console=plain` |
| `-x test` or `--exclude-task test` | Excludes the `test` task from execution via exclusion selection | `./gradlew build -x test` |
| `--continue` | Continues remaining runnable tasks after a failure; the build still fails if errors occurred | `./gradlew test check --continue` |
| `--rerun-tasks` | Forces task actions to re-run, bypassing up-to-date checks for selected tasks | `./gradlew test --rerun-tasks` |
| `--offline` | Instructs Gradle to work offline using dependencies already in cache | `./gradlew test --offline` |
| `-Pkey=value` | Provides a project property if the build uses that property | `./gradlew build -Penv=dev` |

**Reading the meanings accurately:**

- `--dry-run` is useful for inspecting the task graph before execution; it does not run actions and does not confirm that code/tests will succeed. The Wrapper may still need to bootstrap/download Gradle, and the build configuration phase may still execute.
- `-x test` can **skip important tests**; use it only when you understand the consequences, not as a way to fix a failing test.
- `--continue` does not turn a failing build into a passing build: tasks that depend on a failed task still cannot proceed normally; Gradle summarizes failures at the end.
- `--offline` does not guarantee all dependencies are already available. Downloading the Wrapper distribution or an uncached dependency can still fail.

## 9. Task-Specific Options Must Follow That Task

Tasks can declare their own command-line options. For example, in a Java project with a `Test` task named `test`, the `--tests` option filters test classes or methods:

```bash
# The Java Test task must exist and have matching tests
./gradlew test --tests "com.example.CalculatorTest"

# Task in a specific subproject
./gradlew :app:test --tests "com.example.CalculatorTest"
```

`--tests` is an option of the **Test task** provided in the appropriate context, not an option usable on every task. If you run multiple tasks that have their own options, place each task's options immediately after the corresponding task name:

```text
./gradlew taskA --optionOfA=value taskB --optionOfB=value
```

The `taskA`/`taskB` example above is a **syntax pattern**, valid only when the build registers those tasks and options.

When a task option's name collides with a global Gradle option (such as `--profile`), Gradle allows the `--` separator before the task name to disambiguate:

```text
./gradlew [Gradle-options] -- taskName --task-specific-option=value
```

This is special syntax needed when an option name conflicts; you do not need to add `--` to every ordinary command. To see what options a task supports, use `./gradlew help --task taskName`.

## 10. Checking Task Existence and Previewing What a Command Will Do

Before running an unfamiliar command or a large build on CI, inspect the information first:

```bash
# List projects
./gradlew projects

# Published tasks
./gradlew tasks

# Broader listing, may include tasks hidden by default
./gradlew tasks --all

# Details for a specific task
./gradlew help --task build

# Preview selected tasks and dependencies without running actions
./gradlew clean build --dry-run
```

Note that `help --task build` can show multiple paths if different projects all have a `build` task. When a short command does not clearly specify a module, this information helps decide whether to use `:app:build`, `:library:build`, or the `build` task selector.

Gradle supports **abbreviated task names** if the abbreviation uniquely identifies a matching task, including certain camelCase patterns. For instance, `che` can sometimes resolve to `check`. However, abbreviations easily become ambiguous when plugins or tasks are added, so in scripts, documentation, and CI you should write **full task names and project paths**.

## 11. Execution Order, Errors, and Return Values

Suppose a user types:

```bash
./gradlew clean build
```

Gradle parses the two requested tasks, resolves dependencies, and builds the task graph. `clean`/`build` are tasks provided by the appropriate plugins. Tasks such as compile/test/package may be pulled in by `build`; each shared task is scheduled at most once per invocation. Gradle respects the safety ordering implied on the command line, but the exact order between tasks depends on the graph and execution constraints.

If task B must **always wait for** task A, you can express the dependency `B.dependsOn(A)` in the build script. If you only need ordering preference when both are executed, you can use a `mustRunAfter` relationship. They serve different purposes; merely listing names in order on the command line does not fully replace task configuration.

By default, when a task fails, Gradle stops related remaining work; use `--continue` to keep running independent runnable tasks. In a terminal or CI, a **non-zero exit code** indicates that the invocation failed. Do not judge success just because a few tasks completed.

Do not assume a fixed stdout for `build`, `test`, or `clean` from task names alone: output and results depend on plugins, dependencies, the operating system, Java, cache state, and the project's source code.

## 12. Common Command-Typing Mistakes

| Situation | Problem | How to Fix |
| --- | --- | --- |
| Typing `gradlew build` on Linux/macOS and getting `command not found` | The terminal does not automatically search the current directory for scripts | Type `./gradlew build` |
| Typing `./gradlew build` and getting `Permission denied` on Unix | The `gradlew` file lacks execute permission | Run `chmod +x gradlew` and commit the executable bit to Git |
| Typing `./gradlew build,test` | Commas do not separate tasks | Use `./gradlew build test` |
| Typing a nonexistent task name | Plugin/configuration has not created that task, or there is a typo | Check `./gradlew tasks --all` and `help --task` |
| Calling `test` at root and unintentionally running tests across multiple modules | `test` is a selector in multi-project builds | Specify `:app:test` or the exact required path |
| Calling `:test` when only subprojects have a `test` task | `:test` targets only the root project | Use `:app:test` or the appropriate task selector |
| A task option is treated as a Gradle option, or placed in the wrong position | Confusing global options with task-specific options | Place the task option right next to the task name; when colliding, use `--` as separator |
| Using `--dry-run` and thinking tests actually ran | `--dry-run` does not execute actions | Re-run without `--dry-run` to actually verify |
| Running `build -x test` and concluding tests PASSED | `-x` excludes `test` from the task graph | Actually run `test` when test verification is required |
| A task appears in multiple dependencies but runs only once | Gradle deduplicates shared tasks within the same graph | This is the intended behavior; do not split into multiple invocations just to force re-runs |

If a command fails before any task is scheduled, identify the failing layer: script not found → Java/Wrapper failed to start → Gradle failed to download → build configuration error → task not found → action/dependency error. Fix only the part belonging to the actual root cause.

## 13. Recommended Practice Workflow

For a newly cloned Gradle repository, follow these steps:

1. At the repository root, identify the Wrapper script for your OS and check the Gradle version with `./gradlew --version`.
2. Use `./gradlew projects` to understand root/subprojects, then `./gradlew tasks --all` to identify actual tasks.
3. Try running **one known task** such as `./gradlew :app:build`, or `./gradlew help` if unsure whether a plugin provides `build`.
4. Use `./gradlew clean build --dry-run` to inspect the tasks that will be included in the graph, if `clean` and `build` exist.
5. Run **multiple real tasks** with `./gradlew clean build`; check the exit code and error logs if any.
6. When you need to run specific multiple modules, specify `./gradlew :app:test :library:test` instead of using an unintended `test` selector.
7. Put build/test commands into project docs or CI with full task names, options in the proper positions, and explicit module paths.

**Key takeaway:** one task is invoked with `./gradlew taskName`; multiple tasks with `./gradlew task1 task2`; a specific module's task with `./gradlew :module:taskName`. Gradle automatically resolves dependencies to execute the task graph and deduplicates shared tasks within a single invocation. Global options control Gradle; task-specific options must stay immediately after the task to which they apply.

## Official Documentation

- [Gradle — Command-Line Interface](https://docs.gradle.org/current/userguide/command_line_interface.html): command syntax, multiple tasks, ordering, options, `--dry-run`, and `--continue`.
- [Gradle — Structuring Multi-Project Builds](https://docs.gradle.org/current/userguide/multi_project_builds_intermediate.html): task paths and task selectors in multi-project builds.
- [Gradle — Controlling Task Execution](https://docs.gradle.org/current/userguide/controlling_task_execution.html): `dependsOn` and ordering rules.
- [Gradle — Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html): how to run the Wrapper across operating systems.
