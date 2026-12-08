# Selecting Tasks by Project Path and Avoiding Ambiguous Same-Named Tasks in Gradle

## 1. The Problem to Solve

In a **multi-project build** (a Gradle project with multiple modules/subprojects), different projects often share task names like `build`, `test`, `check`, `clean`, or a custom task such as `report`. If you run a command that is too generic, Gradle may select **multiple tasks with the same name** across the project tree; if you abbreviate a name, Gradle may pick the wrong one or report an ambiguous name error. This can easily lead to running tests across many modules, building the wrong service, or triggering heavy work when you only meant to act on a single module.

The primary way to stay in control is to use a **full task path**: combining the `project path` with the `task name`, starting with a colon `:` at the root of the build.

~~~text
:app:test                 "test" task of project ":app"
:lib:test                 "test" task of project ":lib"
:services:api:build       "build" task of project ":services:api"
:clean                    "clean" task of the root project, if root has this task
~~~

The colon `:` separates **Gradle project path segments**, not OS directory separators `/`. Every task belongs to a project; `task.path` (for example `:app:test`) uniquely identifies that task within a Gradle build. `:` alone is the root project path; `:test` is the `test` task belonging to the root project. Project names come from the build configuration, primarily `settings.gradle.kts` or `settings.gradle`; a project path usually mirrors its directory location, though it can be mapped to a different directory.

**Working rule:** when you want a task on one specific module, prefer `./gradlew :module-name:taskName`. When you intentionally want to execute same-named tasks across multiple modules, you may use a task selector without `:`.

## 2. Distinguishing Task Name, Project Path, and Task Path

Suppose there is a root project and two subprojects `:app` and `:lib`, each defining a `report` task:

| Component | Example | Meaning |
| --- | --- | --- |
| Root project | `:` | Root project of the current build. |
| Project path | `:app`, `:lib` | Project address in the Gradle hierarchy. |
| Task name | `report` | Task name within **one** project; this name can repeat in other projects. |
| Full task path | `:app:report` | The `report` task belonging specifically to `:app`. |
| Task at root | `:report` | The `report` task of the root project. |
| Task in nested project | `:services:api:report` | The `report` task belonging to `:services:api`, when that project exists. |

Comparing invocations **from the build root directory**:

| Command | What does Gradle select? |
| --- | --- |
| `./gradlew report` | Task selector: selects `report` tasks in root and subprojects within the selector's scope. If multiple projects have this task, **multiple tasks may run** rather than raising a duplicate-name error by default. |
| `./gradlew :report` | Selects only the `report` task at root (and its task dependencies). |
| `./gradlew :app:report` | Selects only the `report` task in `:app` (and its task dependencies). |
| `./gradlew :lib:report` | Selects only the `report` task in `:lib` (and its task dependencies). |
| `./gradlew app:report` | From root, usually equivalent to `:app:report`; writing the leading `:` makes the absolute path explicit and avoids context dependence. |
| `./gradlew :app:report :lib:report` | Requests the two tasks explicitly identified by path; dependent tasks may also run. |

**Two important notes:**

- `./gradlew report` from root is **not equivalent** to `./gradlew :report`. The first is a selector searching for same-named tasks down the project hierarchy; the second specifies the task at root.
- `./gradlew :app:build` selects only the `build` task in `:app` as its target. Its task dependencies **can still** reside in other projects. "Selecting one exact target task" does not mean every executed task has to live inside `:app`.

Some reporting/utility tasks, such as `help` and `dependencies`, have special selector rules to limit output volume; do not assume every task name without `:` always runs across all projects. For actions requiring strict control, use the full path.

## 3. Runnable Kotlin DSL Example

Create a small project with an existing **Gradle Wrapper** to clearly reproduce the same-named task scenario. Directory layout:

~~~text
task-path-lab/
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
├── settings.gradle.kts
├── build.gradle.kts
├── app/
│   └── build.gradle.kts
└── lib/
    └── build.gradle.kts
~~~

Contents of `settings.gradle.kts`:

~~~kotlin
rootProject.name = "task-path-lab"
include("app", "lib")
~~~

Contents of `build.gradle.kts` at **root**:

~~~kotlin
tasks.register("report") {
    group = "verification"
    description = "Print report in root project"
    doLast {
        println("REPORT root")
    }
}
~~~

Contents of `app/build.gradle.kts`:

~~~kotlin
tasks.register("report") {
    group = "verification"
    description = "Print report for app"
    doLast {
        println("REPORT app")
    }
}

tasks.register("checkApi") {
    group = "verification"
    doLast {
        println("CHECK API")
    }
}

tasks.register("checkApp") {
    group = "verification"
    doLast {
        println("CHECK APP")
    }
}
~~~

Contents of `lib/build.gradle.kts`:

~~~kotlin
tasks.register("report") {
    group = "verification"
    description = "Print report for lib"
    doLast {
        println("REPORT lib")
    }
}
~~~

The `report` tasks are registered in **three different projects**, so the three paths `:report`, `:app:report`, and `:lib:report` are three distinct tasks, even though they share the trailing name `report`. No Java plugin is needed to run this example.

From the `task-path-lab` directory, try in turn:

~~~bash
# Linux/macOS: exact single target task in app
./gradlew -q :app:report

# Root task only
./gradlew -q :report

# Intentionally select report across the project tree
./gradlew -q report

# Select two target tasks by full path
./gradlew -q :app:report :lib:report
~~~

With the sample scripts, the **exact stdout of the first command** is:

~~~text
REPORT app
~~~

The **exact stdout of the second command** is:

~~~text
REPORT root
~~~

The third command prints three lines `REPORT root`, `REPORT app`, `REPORT lib`, each once; do not rely on the order of the lines because task scheduling and dependency relationships can change the order. The fourth command prints `REPORT app` and `REPORT lib`, each once, and does not invoke root's `:report` task. Depending on Gradle/terminal, environment warnings or non-task-action logging may appear separately.

On Windows PowerShell, use:

~~~powershell
.\gradlew.bat -q :app:report
.\gradlew.bat --dry-run :app:report
~~~

Do not type Kotlin DSL file syntax into the shell: the `tasks.register(...)` blocks belong in their respective `build.gradle.kts` files. If the project already has a Wrapper, `gradlew`, `gradlew.bat`, and `gradle/wrapper` are kept/committed with the project; the example above merely lists them and does not ask you to rewrite the Wrapper manually.

## 4. Why Duplicate Task Names Do **Not** Necessarily Cause Errors

Gradle clearly separates two mechanisms:

**A. Task selector by name without a project separator**, e.g. `./gradlew report` or `./gradlew test`:

- Gradle searches for tasks with that name within the project corresponding to the execution location and its subprojects.
- If multiple projects have a task named `report`, Gradle can **run all matching tasks**. This is intentional multi-task selection behavior, not an "ambiguous task name" error.
- When run from root, the scope typically includes root and subprojects; when run inside a subproject directory, the selector starts from that project and its child projects. Hence the **working directory** can change the result.
- If no task with that name exists within the evaluated scope, Gradle reports that no matching task was found.

**B. Selecting a single task by full task path**, e.g. `./gradlew :app:report`:

- Gradle receives the exact address of project `:app`, then the task name `report` in that project.
- Other projects that also have `report` do not affect the selection.
- If the project path is wrong, or that project does not have the requested task, Gradle reports an error rather than automatically falling back to a same-named task in another module.

A practical example: both `:app` and `:lib` apply the Java plugin so both have `test`. `./gradlew test` from root can run tests for both; `./gradlew :app:test` selects only `test` of `app`, and Gradle then runs any required dependencies in the task graph. This is a useful way to narrow execution scope when you only need to verify one specific module.

### Working Directory and Absolute Paths

In the root directory:

~~~bash
./gradlew :app:report
./gradlew app:report
~~~

Both commands above target the same task in the example. But if you change into the `app/` directory and run `../gradlew report`, the selector without `:` is interpreted in the context of project `:app`. The absolute path `:app:report` still specifies the same project regardless of where inside the build you invoke the Wrapper:

~~~bash
cd app
../gradlew -q report
../gradlew -q :app:report
~~~

Both of the last two commands print `REPORT app` in this example. **You must invoke the correct path to the Wrapper script** from your current directory: `../gradlew` if the Wrapper is at root; `./gradlew` inside `app` will not exist unless you placed a script there yourself. On Windows, use `..\gradlew.bat` and `.\gradlew.bat` according to your actual location.

## 5. Task Paths in Multi-Level Nested Projects

In large projects, projects can be nested such as `:services:api`, `:services:worker`, `:shared:core`. If the settings file declares:

~~~kotlin
rootProject.name = "platform"
include("services:api", "services:worker", "shared:core")
~~~

Examples of corresponding task paths (assuming those tasks are registered by plugins or build scripts):

~~~text
:services:api:test
:services:worker:build
:shared:core:jar
~~~

Run just the API tests:

~~~bash
./gradlew :services:api:test
~~~

The leading `:` anchors the path to the build root; the segments `services`, `api` specify the project hierarchy; the trailing `test` is the task name. Do not replace with `services/api/test` or `:services/api:test`. In Gradle 9+, project directories declared in settings must exist with appropriate permissions; the example structure merely illustrates project naming and does not create build files for these projects.

If a subproject's physical directory is remapped with `project(":services:api").projectDir = file("backend/http-api")`, its task path is still `:services:api:test`. **A project path is a Gradle identifier**, not a filesystem path to `build.gradle.kts`.

## 6. Abbreviating Project/Task Names: Convenient but Error-Prone

Gradle supports command-line **name abbreviation** when the shortened name uniquely identifies a target. For example, `gradle che` can expand to `check`; `gradle lib:che` can select `:library:check` if there are no conflicting names. Gradle also recognizes uppercase **camelCase** letters and **kebab-case** hyphens: the official docs illustrate that `mAL:cT` can expand to `:my-awesome-library:compileTest`.

Consequence: adding a new module, plugin, or task with a similar name can make an abbreviation **ambiguous**. For example, `app/build.gradle.kts` in Section 3 has both `checkApi` and `checkApp`:

~~~bash
# Unsafe: 'checkAp' can match both checkApi and checkApp
./gradlew :app:checkAp

# Clear: invokes the exact task
./gradlew :app:checkApi
./gradlew :app:checkApp
~~~

In this example, `checkAp` is not specific enough so Gradle reports an ambiguous task selection error; the exact message varies by version. Typing the full `checkApi` runs the action and prints `CHECK API` (when `-q` is also used). A single missing letter can also unexpectedly match a **different** valid abbreviation than intended, so do not use abbreviations in CI or deployment scripts.

Distinguish:

- **Same-named tasks in different projects**: `:app:report` and `:lib:report` are both valid; `./gradlew report` can select both.
- **Ambiguous abbreviation during name resolution**: `:app:checkAp` matches multiple task names in the same selected project and can be rejected.
- **Abbreviated project paths** can also be ambiguous, e.g. `:a:report` if the build has both `:app` and `:admin`. Use full project names.

When you need to check why an abbreviation resolved to a given name, add `--info` to view Gradle's name-resolution messages, though the safest rule is to avoid abbreviations and use full task paths.

## 7. Finding the Right Task Before Running

Four useful commands from the **root project**:

~~~bash
# 1. View project tree and exact paths
./gradlew projects

# 2. View tasks of app, including tasks hidden from the short list
./gradlew :app:tasks --all

# 3. View the report task: paths, description, task type, and options (if any)
./gradlew help --task report

# 4. Preview the planned task graph without running task actions
./gradlew :app:report --dry-run --console=plain
~~~

How to read the output:

- `projects` verifies the paths where projects are actually declared. Do not guess project names from folder names in your IDE.
- `:app:tasks --all` checks which tasks `:app` has and what their full names are. Plain `tasks` may only list grouped tasks; `--all` gives a more complete list.
- `help --task report` returns task info and can list **multiple full paths** when the same name exists in several modules. This command **does not execute `report`'s action**.
- `--dry-run` prints the tasks Gradle intends to run while skipping task actions; the build configuration phase still runs, so do not treat it as an absolute guarantee that no configuration script has side effects.

In the created example, run:

~~~bash
./gradlew :app:report --dry-run --console=plain
~~~

You will see the selected task with path `:app:report` and status `SKIPPED` in the dry-run plan; there will be no `REPORT app` line because `doLast` did not run. Using `--console=plain` makes logs easier to read in terminals and CI. In projects with plugins or complex dependencies, dry-run may show additional dependent tasks: what to look for is **which task was selected as the target and which tasks accompany it**.

If you are unsure whether two same-named tasks come from a plugin or a build script, `help --task taskName` and `tasks --all` are good starting points; in large projects, supplement by searching for `tasks.register`/`tasks.named` in the build scripts once you have identified the relevant project.

## 8. Real-World Scenarios and How to Choose the Command

| Need | Recommended Command | Why |
| --- | --- | --- |
| Run tests only for the `app` module | `./gradlew :app:test` | Locks onto `app`'s `test` task; assumes `app` has a `test` task. |
| Run tests for `app` and `lib` | `./gradlew :app:test :lib:test` | Explicitly names two target tasks; easy to script. |
| Run all matching `test` tasks in the build from root | `./gradlew test` | Uses the task selector intentionally. |
| Build only the API service | `./gradlew :services:api:build` | Fully identifies the nested project. |
| Clean only root | `./gradlew :clean` | Avoids accidentally selecting `clean` in subprojects. |
| Clean all projects that have `clean` | `./gradlew clean` | Intentionally uses the tree-wide selector. |
| Inspect the execution path before actually running | `./gradlew :app:build --dry-run` | Previews the task graph and planned dependencies. |
| Run a custom same-named task in `lib` | `./gradlew :lib:report` | Avoids colliding with `report` in root and `app`. |
| Check a long task name you do not remember exactly | `./gradlew :app:tasks --all` | Looks up the full name instead of abbreviating. |

For CI, Jenkinsfiles, GitHub Actions, or internal scripts, write literal commands with absolute project paths, for example:

~~~bash
./gradlew --no-daemon :app:test :lib:test --console=plain
~~~

`--no-daemon` is a runtime environment option and does not affect path resolution; omit or include it depending on CI needs. If you only need to test `app`, write `:app:test`; do not write `test` expecting Gradle to infer the module from the CI job name. In the logs, task lines like `> Task :app:test` confirm which tasks actually entered the task graph.

## 9. Safe Task-Selection Workflow

1. **Define the target:** do you need to run the task on one module or multiple modules? If only one, use the full path `:module:task`.
2. **Verify project paths:** run `./gradlew projects`, especially after changing multi-project structure or editing the settings file.
3. **Verify task names:** run `./gradlew :module:tasks --all` or `./gradlew help --task taskName`; pick the full name with exact casing.
4. **Preview the plan:** run `./gradlew :module:task --dry-run` if the task has high impact or you are unsure of the dependency graph.
5. **Execute with the Wrapper:** run `./gradlew :module:task` from root; on Windows use `.\gradlew.bat :module:task`.
6. **Read logs by full path:** inspect executed tasks and dependent tasks; if unexpected tasks appear, check selectors, dependencies, working directory, or task configuration.
7. **Lock commands in automation:** avoid abbreviations and avoid bare task selectors when you actually want only one project.

This workflow eliminates both risks: **selectors running multiple same-named tasks** and **abbreviations causing wrong/ambiguous selection**.

## 10. Common Errors and How to Handle Them

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Running `./gradlew test` shows `:app:test` and `:lib:test` | Used a task selector without specifying a project. | If you only want `app`, use `./gradlew :app:test`; if you want all, this is normal behavior. |
| Running `./gradlew :test` reports not found even though `:app:test` exists | `:test` only looks for the `test` task **at root**. | Use `:app:test`, do not drop the project path. |
| Abbreviated command reports ambiguous task | Multiple tasks or projects match one abbreviation. | Check `projects`/`tasks --all` and type the full name of each segment. |
| Running a command without `:` from two directories produces different task sets | Task selector depends on the working directory's project context. | Run from root and use absolute `:module:task` paths for unambiguous context. |
| `Project 'api' not found` | Declared project path differs from expectation; module is nested or renamed. | Check `settings.gradle.kts` and `./gradlew projects`, use the actual path such as `:services:api`. |
| `Task 'deploy' not found in project ':app'` | Task `deploy` is not registered in `app`, or the plugin is not applied to `app`. | Run `./gradlew :app:tasks --all`, check `app`'s build script/plugins. |
| Specified `:app:build` but logs still show tasks in `:lib` | `app` task depends on a task or artifact in `lib`. | Inspect the graph with `--dry-run`; distinguish **target task** from **dependent tasks**. |
| Running `./gradlew :app:tasks` shows fewer tasks than expected | Default listing focuses on grouped or basic tasks. | Try `./gradlew :app:tasks --all`; check plugin/task registration. |
| CI command behaves differently from manual developer invocation | Different working directory, global Gradle vs Wrapper, or abbreviations. | Standardize on running from root with the Wrapper, full paths, and identical arguments. |
| Typing `app/test` or `:app/test` is rejected as an invalid task path | Used filesystem `/` instead of the Gradle project path separator. | Fix to `:app:test`. |

## 11. Self-Check Exercises

Using the exact example in Section 3, determine the outcome before running:

1. Which command prints only `REPORT lib`? **`./gradlew -q :lib:report`**.
2. Which command prints only `REPORT root`? **`./gradlew -q :report`**.
3. Which command invokes all three `report` tasks of root, app, and lib from root? **`./gradlew -q report`** (do not assume print order).
4. Is `./gradlew :app:checkAp` safe? **No**. Both `checkApi` and `checkApp` match this prefix; invoke the full `:app:checkApi` or `:app:checkApp`.
5. Which command shows what tasks `:app` actually has? **`./gradlew :app:tasks --all`**.
6. Does `./gradlew :app:report --dry-run` print `REPORT app` from `doLast`? **No**. It shows the execution plan without running task actions.
7. Can you guarantee that running `:app:build` will not run any task from `lib`? **No**. `app`'s dependency graph may include `lib` tasks.

## Official References

- [Gradle Command-Line Interface](https://docs.gradle.org/current/userguide/command_line_interface.html): invoking tasks in multi-project builds, task selectors, name abbreviations, `--dry-run`, `--info`, `tasks`, and `help --task`.
- [Structuring Multi-Project Builds](https://docs.gradle.org/current/userguide/intro_multi_project_builds.html): project paths, task names, full task paths, and name-based task scoping.
- [Multi-Project Builds](https://docs.gradle.org/current/userguide/multi_project_builds.html): declaring subprojects, `include(...)`, and mapping project paths.
- [Gradle Task API](https://docs.gradle.org/current/dsl/org.gradle.api.Task.html): every task belongs to a project and has an identifying path.
