# Inspecting `help`, `tasks`, `projects`, `properties`, and Full Task Paths in Gradle

## 1. Objective and Big Picture

When taking over a Gradle build, before running `build`, `test`, or editing build scripts, you should be able to answer five questions:

1. **What Gradle options can I use?** → `--help`; to know what a task does and what arguments it accepts → `help --task ...`.
2. **What tasks exist in the build?** → `tasks`, `tasks --all`, and `tasks --group=...`.
3. **What projects/subprojects does the build contain?** → `projects`.
4. **What properties does a project have?** → `properties` and `properties --property=...`.
5. **How do I invoke the exact task of a specific project?** → use a **full task path** such as `:app:test` or `:lib:build`.

The four names `help`, `tasks`, `projects`, and `properties` are **built-in reporting tasks** in Gradle. They differ from CLI options such as `--help` and `--version`. Most of the operations below are primarily for inspection, yet Gradle may still **initialize/configure the build and download plugins** to produce the report data; therefore, environment or plugin errors can still appear before output is printed.

**Command convention in this lesson:** main examples use `./gradlew` from the repository root on Linux/macOS. On Windows PowerShell, replace it with `.\gradlew.bat`; in Command Prompt, replace it with `gradlew.bat`. Use the Gradle Wrapper committed to the repository so different machines do not run different Gradle versions.

## 2. Quick Lookup from the Terminal

| Need to know | Linux/macOS | Meaning |
| --- | --- | --- |
| General CLI options | `./gradlew --help` | List of Gradle flags/options, such as `--offline` and `--console` |
| Basic help info | `./gradlew help` | Runs the `help` task in the build |
| Info for one task | `./gradlew help --task greet` | Task path, task type, description, and task options if any |
| Projects | `./gradlew projects` | Root project / subproject structure |
| Common tasks | `./gradlew tasks` | Primarily tasks assigned to a group |
| Extended list | `./gradlew tasks --all` | Shows additional ungrouped tasks and related tasks |
| Tasks in a group | `./gradlew tasks --group=learning` | Filters the group named `learning` |
| Project properties | `./gradlew properties` | Reports properties of the selected project |
| Single property | `./gradlew properties --property=version` | Queries a specific key |
| Subproject tasks | `./gradlew :app:tasks --all` | Views tasks in the context of project `:app` |
| Run one exact task | `./gradlew :app:greet` | Runs the `greet` task belonging to `:app` |

A Gradle command typically has the form:

```text
./gradlew [task-path-or-task-name ...] [--option ...]
```

The `:` character separates segments of a **Gradle project path / task path**, not Windows or Unix directory separators. Use `--console=plain` when you need plain-text logs that are easy to read in a terminal or CI; `-q`/`--quiet` suppresses most lifecycle-level logs when you only want to view reports or `println` output.

## 3. Runnable Demo Project

To see why full task names matter, consider **a multi-project build** with root `:` and two subprojects `:app` and `:lib`. These are standalone Groovy DSL files you can create in a demo directory with a working Gradle Wrapper.

```text
cli-lookup-lab/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
├── app/
│   └── build.gradle
└── lib/
    └── build.gradle
```

`settings.gradle`:

```groovy
rootProject.name = 'cli-lookup-lab'
include 'app', 'lib'
```

`build.gradle` at root:

```groovy
tasks.register('rootReport') {
    group = 'learning'
    description = 'Print task label at root project'
    doLast {
        println 'Hello from :rootReport'
    }
}
```

`app/build.gradle`:

```groovy
ext.moduleRole = 'application'

tasks.register('greet') {
    group = 'learning'
    description = 'Print greeting from app'
    doLast {
        println 'Hello from :app:greet'
    }
}
```

`lib/build.gradle`:

```groovy
ext.moduleRole = 'library'

tasks.register('greet') {
    group = 'learning'
    description = 'Print greeting from lib'
    doLast {
        println 'Hello from :lib:greet'
    }
}
```

**Explanation:** `include 'app', 'lib'` declares two subprojects. Root has task `rootReport`; `app` and `lib` both have a task named `greet`, but because they belong to two different projects, their **task paths do not collide**. `group` and `description` are metadata that make `tasks`/`help` reports readable; `ext.moduleRole` is a custom property to inspect with `properties`. This example needs no Java sources or Java plugin because it only registers tasks with `println` actions.

If the demo directory does not yet have a Wrapper, first generate one using a temporarily installed Gradle, e.g., `gradle wrapper`; then use the Wrapper script for all commands below. For a real repository that already has a Wrapper, skip this creation step. Do not overwrite `settings.gradle` and `build.gradle` of an active working project just to run the demo.

## 4. `--help` and the `help` Task: Same Word, Different Purposes

### 4.1. `--help`: Look Up Gradle Command Options

```bash
./gradlew --help
./gradlew --version
```

- `--help` (or `-h`) displays usage and general Gradle options, then exits.
- `--version` (or `-v`) displays the Gradle version and JVM/OS environment info; it does not run tasks.
- These are **CLI options**, not tasks defined in `build.gradle`.

For example, to understand `--offline`, `--stacktrace`, `--info`, `--console=plain`, check `--help` first.

### 4.2. `help`: Support Task Inside a Gradle Build

```bash
./gradlew help
./gradlew -q help
```

The first command runs the `help` task; the second uses `-q` to reduce Gradle log lines. This is a good starting point when you only know the repository path and want to verify that Gradle can load the build configuration. It does not report the project's task list; to find tasks, use `tasks`.

### 4.3. `help --task <name>`: Look Up Information About a Specific Task

```bash
./gradlew -q help --task greet
./gradlew -q help --task rootReport
```

In the demo build, `help --task greet` finds information for both `:app:greet` and `:lib:greet`. A task report typically includes:

- **Paths**: full task paths matching the queried name.
- **Type**: the task class/type.
- **Options**: options supported by the task; some plugin-provided tasks have their own options.
- **Description** and **Group**: description/group used to organize tasks.

Example **illustrative excerpt structure** (exact detail lines depend on Gradle and plugin versions):

```text
Detailed task information for greet

Paths
    :app:greet
    :lib:greet

Description
    ...
Group
    learning
```

Because the name `greet` does not belong to only one project, **do not infer the target project from the short name alone**. Check the `Paths` section and invoke `:app:greet` or `:lib:greet` when you want to target precisely.

**Note on argument order:** `--task` here is an option of the `help` reporting task, so write it right after the task: `help --task greet`. Options specific to other tasks should also be placed immediately after the task to which they apply. For instance, the Java `test` task has `--tests`, but `--tests` is not a general option for every task.

## 5. `projects`: View Multi-Project Structure

```bash
./gradlew projects
./gradlew -q projects
```

With the demo build, you will see the root project `cli-lookup-lab` along with two projects at paths `:app` and `:lib`. Corresponding structure diagram:

```text
:                    root project "cli-lookup-lab"
├── :app             subproject app
└── :lib             subproject lib
```

This is a **structural diagram**, not a verbatim copy of full stdout; report formatting varies across Gradle versions. Most importantly, distinguish:

| Notation | What is it? |
| --- | --- |
| `:` | Gradle project path of root |
| `:app` | Gradle project path of subproject app |
| `:lib` | Gradle project path of subproject lib |
| `:app:greet` | Gradle **task path** of task `greet` in project `:app` |

`projects` answers "Which subprojects exist?" but does not list every detailed task. If `:app` is missing, check the `include` declarations in `settings.gradle`/`settings.gradle.kts` and the actual project names. In nested builds, you may see `:services:payment`; its corresponding task takes the form `:services:payment:build`.

**Project paths do not have to match physical directory names:** Gradle can map a different `projectDir` or rename projects. When constructing commands, trust the **paths reported by Gradle**, rather than guessing from folder names.

## 6. `tasks`: Finding Available Tasks and Report Scope

### 6.1. Standard Listing

```bash
./gradlew tasks
./gradlew :app:tasks
./gradlew :lib:tasks
```

The `tasks` report groups tasks by `group`, along with their `description` if set. In the demo, custom tasks appear in the `learning` group. Plugins commonly add groups such as `build`, `verification`, `help`; **the `test` task is not always present**, since it depends on which plugins the build applies.

`./gradlew tasks` focuses on the root context and listing tasks in the build; `./gradlew :app:tasks` requests the report in the context of subproject `:app`. How related subproject tasks are listed in the report can vary depending on task types and Gradle versions, so when you want to inspect a specific project, always specify its project path.

### 6.2. `tasks --all`: Expanding the Report

```bash
./gradlew tasks --all
./gradlew :app:tasks --all
```

By default, `tasks` primarily displays tasks that have been assigned a group. `--all` additionally shows ungrouped tasks and extended task info, helping locate technical tasks hidden from the default list. Even so, the list can be very long in large builds. Select the project first via `:app:tasks --all` to narrow the scope.

`tasks --all` **does not mean every task across the build can be invoked by short name and run only one copy**. A task name may appear in multiple projects, and task selector behavior must be distinguished from full task paths.

### 6.3. `tasks --group=<group>`: Filtering by Group

```bash
./gradlew tasks --group=learning
./gradlew :app:tasks --group=learning
```

This option filters by the **task's `group` value**, not Java package names or project names. For example, `group = 'learning'` in the build scripts in Section 3 makes the `learning` group appear in the report. If a group name contains spaces, quote the value:

```bash
./gradlew tasks --group="build setup"
```

Group labels are defined by tasks/plugins, so **there is no fixed taxonomy universal to all builds**. Do not treat `--group=verification` as a filter for "all tests" if a plugin has not assigned a task to that group.

### 6.4. Why Is the Task You Expect Missing?

Before concluding a task does not exist, check in order:

1. Have you selected the right project? `:app:tasks` and `:lib:tasks` can differ.
2. Do you need `--all` because the task has no group assigned?
3. Has the plugin that creates the task been applied? The `test` task is usually created by the Java plugin.
4. Is the task only registered conditionally based on a profile, environment, or custom plugin?
5. Are the task name and casing exact? Names are case-sensitive; do not rely on approximate names when you need reliable commands.

If you need to know what **options** a task accepts, `help --task taskName` is usually better suited than reading the whole `tasks` listing.

## 7. `properties`: Inspecting Project Properties

```bash
./gradlew properties
./gradlew :app:properties
./gradlew :lib:properties
```

The `properties` task prints the properties of the **selected project**, including many Gradle system properties and properties declared by build scripts or plugins. The report can be long and show object values in internal representations; it is **not** a command for listing files in a directory.

In the demo, `app/build.gradle` declared `ext.moduleRole = 'application'`. Query a single property specifically:

```bash
./gradlew -q :app:properties --property=moduleRole
./gradlew -q :lib:properties --property=moduleRole
```

The expected lines in the two reports are respectively:

```text
moduleRole: application
```

```text
moduleRole: library
```

These are the **relevant value lines**, not the entire stdout: Gradle also typically prints a project header and separator lines. You can look up built-in properties such as `name`, `path`, `group`, and `version`:

```bash
./gradlew -q :app:properties --property=path
./gradlew -q :app:properties --property=version
```

Do not confuse these concepts:

- `properties` is the **task that reports project properties**.
- `gradle.properties` is the **Gradle/build configuration file**, which can contribute property values.
- `-Pkey=value` or `--project-prop=key=value` is the **CLI option to supply a project property for an invocation**, e.g. `./gradlew properties --property=environment -Penvironment=local`.
- `-Dkey=value` passes a **Java system property** and has different semantics; do not substitute `-D` for `-P` arbitrarily.

**Security:** `properties` can expose sensitive information if a project stores tokens or passwords as project properties. Do not paste full stdout publicly or into issues/CI artifacts without reviewing it first. Prefer `--property=...` for the specific key you need to check; even a single property can still be a secret.

## 8. Task Names, Full Task Paths, and Task Selectors

### 8.1. How Full Paths Are Formed

Formula:

```text
:<project-1>:<project-2>:...:<taskName>
```

For the demo:

| Command or path | Target / Meaning |
| --- | --- |
| `:rootReport` | Task `rootReport` defined on root `:` |
| `:app:greet` | Task `greet` in project `:app` |
| `:lib:greet` | Task `greet` in project `:lib` |
| `greet` | **Task selector**: can select matching `greet` tasks within the build scope |
| `app:greet` from root | Form without leading `:`; usually points to `:app:greet`, though depends on current project |
| `:services:payment:test` | Task `test` of nested project `:services:payment`, if that project/task exists |

The leading `:` indicates an absolute path from the root of the Gradle build. Use full paths in CI/scripts that require determinism, especially when multiple modules share tasks named `build` or `test`.

### 8.2. Running One Exact Task: Clear Verifiable Output

```bash
./gradlew -q :rootReport
./gradlew -q :app:greet
./gradlew -q :lib:greet
```

With the exact sample scripts from Section 3, **the stdout printed by each task** is respectively:

```text
Hello from :rootReport
```

```text
Hello from :app:greet
```

```text
Hello from :lib:greet
```

Each output block is from **a separate invocation**. `-q` suppresses non-essential Gradle logs; environment-dependent errors/warnings or plugin download messages may still appear.

### 8.3. How Does Typing `greet` Differ from `:app:greet`?

```bash
./gradlew greet
./gradlew :app:greet
```

In this example, when invoked from **root**, `greet` is a **task selector**: Gradle can execute both `:app:greet` and `:lib:greet` because both projects register a task with the same name. By contrast, `:app:greet` selects only the task belonging to `:app` (and its dependencies, if any).

Common example in multi-module Java projects:

```bash
./gradlew test
./gradlew :app:test
./gradlew :lib:test
```

- `test` from root can select `test` tasks across multiple subprojects.
- `:app:test` selects the exact task belonging to project `:app`.
- If root **does not have** a `test` task, `:test` is invalid whereas `test` or `:app:test` may still be valid.

**There is no rule that "a short name always runs the root task."** You need to know the project context and how Gradle task selectors work. A specified task can also run prerequisites via `dependsOn`; "selecting one task" does not imply you will see only one task in the log.

### 8.4. Abbreviations Are Supported, but Use with Caution

Gradle supports abbreviating project/task names when the abbreviation is unambiguous; for instance, long camelCase names can be matched by uppercase initial letters. When multiple names match or resemble each other, abbreviations can become ambiguous or change meaning when tasks/plugins are added.

```bash
./gradlew :app:greet
./gradlew :app:greet --info
```

`--info` provides extra details during name resolution and build configuration. For CI or documentation, **prefer full names** so both readers and automated tools unambiguously target the same thing.

## 9. Workflow for Exploring an Unfamiliar Repository

Suppose you have just cloned a repository with a Gradle Wrapper and do not know which project contains the task to run.

**Step 1 — Verify the tool and options:**

```bash
./gradlew --version
./gradlew --help
./gradlew help
```

**Step 2 — Inspect the project tree:**

```bash
./gradlew projects
```

Note the exact reported project paths, such as `:app`, `:lib`.

**Step 3 — Look up tasks in the target project:**

```bash
./gradlew :app:tasks
./gradlew :app:tasks --all
```

If you know a custom group defined by the build, filter with `:app:tasks --group=learning`. For Java applications, look in the `build` / `verification` groups if plugins created those tasks.

**Step 4 — Check task details and options:**

```bash
./gradlew help --task greet
```

Review the `Paths`, `Description`, and `Options` sections. When multiple tasks share a name, choose the desired full path.

**Step 5 — Inspect needed properties:**

```bash
./gradlew :app:properties --property=moduleRole
```

This is just an example when the project has a `moduleRole` property; for other repositories, choose an existing key. Do not print all properties when you only need to inspect one key.

**Step 6 — Run the task by exact address:**

```bash
./gradlew :app:greet
```

If you only want to check **which tasks Gradle would select** before executing actions, use:

```bash
./gradlew :app:greet --dry-run
```

`--dry-run` skips task actions and prints the planned tasks; it may still perform build configuration work, so it does not replace a real run. When adding to CI, invoke the full task path and check the process exit code.

## 10. Using from Windows, Linux, and macOS

Tasks and paths after the script name are **identical**; the main difference is how you invoke the script:

| Action | Bash/zsh Linux, macOS | PowerShell | Command Prompt |
| --- | --- | --- | --- |
| List projects | `./gradlew projects` | `.\gradlew.bat projects` | `gradlew.bat projects` |
| Tasks in app | `./gradlew :app:tasks --all` | `.\gradlew.bat :app:tasks --all` | `gradlew.bat :app:tasks --all` |
| Task help | `./gradlew help --task greet` | `.\gradlew.bat help --task greet` | `gradlew.bat help --task greet` |
| Property in app | `./gradlew :app:properties --property=moduleRole` | `.\gradlew.bat :app:properties --property=moduleRole` | `gradlew.bat :app:properties --property=moduleRole` |
| Run specific task | `./gradlew :app:greet` | `.\gradlew.bat :app:greet` | `gradlew.bat :app:greet` |

Open your terminal at the **Gradle build root** to use these commands as written. If you open a terminal inside `app/`, you need a relative path to the Wrapper, such as `../gradlew` on Linux/macOS. Project/task paths still use `:` uniformly across all three OSes; do not change `:app:greet` to `app\greet` or `app/greet`.

## 11. Common Errors and How to Verify

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `Task 'greet' not found` | Wrong project selected, typo in name, or task not created | `projects` → `:app:tasks --all` → `help --task greet`; check plugins/configuration |
| `Project 'app' not found` | `:app` is not included or its actual path differs | `./gradlew projects` and use the project path shown in the report |
| `:test` fails while `test` runs | Root lacks `test`, while subprojects have a `test` task | Use `:app:test` for a single module; if targeting multiple modules, understand the `test` selector |
| `tasks` does not show the expected task | Task has no group assigned, or checking root instead of subproject | `:app:tasks --all`; inspect build script/plugins |
| `help --task greet` lists multiple paths | Same task name across multiple projects | Invoke `:app:greet` or `:lib:greet` explicitly |
| `properties --property=...` does not return the expected value | Property does not exist in selected project, or wrong name/casing | Verify the project, key, and configuration source; do not assume a property from another project |
| Running `gradle tasks` gives different output from teammates | Globally installed Gradle differs from Wrapper version | Use the repository's `./gradlew` or `.\gradlew.bat` |
| `./gradlew: Permission denied` | Unix script lacks execute bit | `chmod +x gradlew`; ensure Git commits the executable bit |
| PowerShell says `gradlew` is not recognized | Missing `.\` prefix or Windows script absent | At root, run `.\gradlew.bat tasks` |
| `properties` report pasted into issue leaks sensitive info | Printing all project properties containing secrets | Limit queries with `--property`, mask/redact values before sharing |

**Note:** depending on Gradle/plugins, a task may only be registered after a configuration step or under certain conditions. A report is a snapshot of the **build as configured** on your machine, and does not guarantee the task exists across every branch or environment.

## 12. Self-Check Exercises

Using the `cli-lookup-lab` build in Section 3, perform the following:

1. Use one command to see which subprojects root has. Answer: `./gradlew projects`, looking for `:app` and `:lib`.
2. List tasks belonging to the `learning` group in the `app` project. Answer: `./gradlew :app:tasks --group=learning`.
3. Find the paths that have a `greet` task and its description. Answer: `./gradlew -q help --task greet`; compare `:app:greet` with `:lib:greet`.
4. Fetch only the `moduleRole` property of `lib`. Answer: `./gradlew -q :lib:properties --property=moduleRole`; value `library`.
5. Print the greeting for only the `app` project without running the same-named task in `lib`. Answer: `./gradlew -q :app:greet`; task stdout is `Hello from :app:greet`.
6. Compare `./gradlew greet` with `./gradlew :app:greet`. The first is a task selector from root that can select both `app` and `lib`; the second explicitly targets project `app`.
7. Want to see tasks that have not been assigned to any group? Answer: `./gradlew :app:tasks --all`.
8. Want to look up CLI flags (as opposed to task metadata)? Answer: `./gradlew --help`.

Verify yourself by **reading the `Paths` section in `help --task` and project paths in `projects`**, rather than looking solely at display names in an IDE.

## 13. Key Takeaways for Real Projects

- **`--help`**: view general Gradle options. **`help --task X`**: view metadata and options for task X.
- **`projects`**: find project paths. **`tasks`/`tasks --all`**: find tasks. **`properties`/`--property`**: inspect specific project properties.
- **Absolute task paths** have the form `:project:subproject:task`; `:task` is a root task. Task names without `:` can act as task selectors and match multiple tasks.
- In multi-module builds, repeated operations in CI or official guides should invoke **full task paths** to avoid accidentally running other modules.
- Use the committed Wrapper so environments invoke the same Gradle version; be careful when sharing `properties` stdout because it may contain sensitive data.

## Official Documentation

- [Gradle — Command-Line Interface](https://docs.gradle.org/current/userguide/command_line_interface.html): task selectors, multi-project task paths, project reporting, `help --task`, `tasks`, `projects`, `properties`.
- [Gradle — Command-Line Interface Basics](https://docs.gradle.org/current/userguide/command_line_interface_basics.html): command syntax and options.
- [Gradle — Multi-Project Builds](https://docs.gradle.org/current/userguide/multi_project_builds.html): declaring subprojects, Gradle project paths.
- [Gradle — Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html): using the Wrapper consistently across machines.
