# Controlling Logging, Stacktraces, Warning Modes, and Console Output in Gradle

## 1. Objective and Overview Model

A Gradle command can succeed yet print too little to understand what happened, or print thousands of lines that obscure the root cause. To read and tune output effectively, distinguish **four independent option groups**:

| Group | Question Solved | Typical Options |
| --- | --- | --- |
| **Log level** | **How much** activity information does Gradle print? | `--quiet`, `--warn`, `--info`, `--debug` |
| **Stacktrace** | What is the **exception call chain** when a build fails? | `--stacktrace`, `--full-stacktrace` |
| **Warning mode** | How does Gradle **display and handle build warnings**? | `--warning-mode=all`, `summary`, `none`, `fail` |
| **Console mode** | How are **colors, progress, and formatting** rendered? | `--console=plain`, `auto`, `colored`, `rich`, `verbose` |

These groups complement one another: `--info` does not automatically enable full stacktraces; `--warning-mode=all` does not turn all logs into WARN; `--console=plain` does not reduce the number of log events. Picking the right group saves debugging time and keeps CI logs stable.

In this lesson, run commands from the project root containing the Gradle Wrapper:

```bash
./gradlew help --console=plain          # Linux/macOS
```

```powershell
.\gradlew.bat help --console=plain     # Windows PowerShell
```

The Gradle Wrapper ensures the project's exact Gradle version is used. `help` is usually available; `build`, `test`, and other tasks depend on plugins and the project. Global options can appear before or after the task: `./gradlew --info help` is equivalent to `./gradlew help --info`. Run `./gradlew --help` to see the exact options of the version in use.

## 2. Log Level: Adjusting Verbosity

Gradle uses a multi-level logging system. From least to most output:

1. **ERROR**: critical errors.
2. **QUIET**: important messages designed to remain visible even with `--quiet`.
3. **WARN/WARNING**: standard warning messages.
4. **LIFECYCLE**: execution milestones and build status. This is the **default level**.
5. **INFO**: extra details about configuration, tasks, and internal processing.
6. **DEBUG**: most detailed diagnostic logging; can be very verbose.

Option reference table:

| Command | Log Threshold | Best Used When |
| --- | --- | --- |
| `-q`, `--quiet` | QUIET and above | You want to suppress progress messages. |
| `-w`, `--warn` | WARN and above | You only care about warnings and critical messages. |
| No flag | LIFECYCLE and above | Normal runs, default. |
| `-i`, `--info` | INFO and above | Investigating why tasks ran or were skipped, configuration, and dependencies. |
| `-d`, `--debug` | DEBUG and above | Deep technical tracing when INFO is not enough. |

"Threshold" means a more verbose level **includes** the levels above it; `--info` still shows ERROR, QUIET, WARN, and LIFECYCLE. `--quiet` does not silence every line: `logger.quiet(...)` and ERROR messages can still appear. Per the documentation, Gradle by default routes `println(...)` output in build scripts to QUIET-level logs; therefore using `println` for debugging can produce unexpected output even in quiet mode.

Try running and comparing the same task:

```bash
./gradlew help --quiet --console=plain
./gradlew help --warn --console=plain
./gradlew help --console=plain
./gradlew help --info --console=plain
./gradlew help --debug --console=plain
```

Actual output volume depends on Gradle, plugins, and the project; these commands **do not guarantee** a fixed line count. INFO is usually the first investigation step. DEBUG can log environment variables, repository/account credentials, or sensitive configuration values; avoid enabling it by default on public CI and inspect carefully before sharing logs.

### 2.1. Runnable Example with Kotlin DSL

Add the following task to `build.gradle.kts` in a Kotlin DSL project:

```kotlin
tasks.register("demoLogLevels") {
    doLast {
        logger.error("E: error")
        logger.quiet("Q: quiet")
        logger.warn("W: warning")
        logger.lifecycle("L: lifecycle")
        logger.info("I: info")
        logger.debug("D: debug")
    }
}
```

Run in sequence:

```bash
./gradlew demoLogLevels --quiet --console=plain
./gradlew demoLogLevels --console=plain
./gradlew demoLogLevels --info --console=plain
./gradlew demoLogLevels --debug --console=plain
```

Considering **only the E/Q/W/L/I/D lines emitted by the task itself**, expect:

| Mode | Task Lines Printed |
| --- | --- |
| quiet | `E`, `Q` |
| lifecycle (default) | `E`, `Q`, `W`, `L` |
| info | `E`, `Q`, `W`, `L`, `I` |
| debug | `E`, `Q`, `W`, `L`, `I`, `D` |

Task headers, build summaries, other errors, or internal Gradle logs may also appear; do not treat this table as **complete exact stdout**. When writing real plugins or tasks, use `logger.lifecycle/info/debug/warn/error` properly to control output instead of scattering `println`.

## 3. Stacktrace: Finding the Call Chain on Failure

A failed build normally prints `FAILURE: Build failed with an exception.` along with `What went wrong` and `Try` sections. These describe the initial cause. Stacktraces reveal which call chain led to the exception, especially when a Gradle plugin or custom task throws an error.

| Flag | Behavior | When to Use |
| --- | --- | --- |
| No flag | Prints mainly the summary error report; some internal exceptions still include a trace. | Normal runs. |
| `-s`, `--stacktrace` | Prints a standard stacktrace, potentially trimming less useful frames. | **First choice** when hitting an unclear error. |
| `-S`, `--full-stacktrace` | Prints the complete stacktrace, often much longer, especially in Groovy. | When the truncated trace is not enough to find the cause. |

Examples:

```bash
./gradlew test --stacktrace --console=plain
./gradlew test --info --stacktrace --console=plain
./gradlew test --full-stacktrace --console=plain
```

`--info` explains what happened leading up to the error; `--stacktrace` shows which frames the exception passed through. Combine both flags when needed. Do not rely on `--debug` as a substitute: Gradle's Logging documentation recommends passing `--stacktrace` explicitly when you need a build failure trace, even when using DEBUG.

### 3.1. Triggering an Error to Compare

In `build.gradle.kts`, add:

```kotlin
tasks.register("failForStacktrace") {
    doLast {
        throw GradleException("Demo failure for stacktrace")
    }
}
```

Run:

```bash
./gradlew failForStacktrace --console=plain
./gradlew failForStacktrace --stacktrace --console=plain
```

**Both runs intentionally fail (non-zero exit code)**. The cause message typically includes:

```text
Execution failed for task ':failForStacktrace'.
> Demo failure for stacktrace
```

With `--stacktrace`, output also includes the exception trace and related frames. File names, line numbers, and frame order vary by version and environment, so do not assume a fixed full output. Read from the `What went wrong` message, then trace `Caused by` and frames pointing to code you control. For forked Java or test processes outside Gradle, also check that process's own stdout/stderr or test reports; Gradle stacktraces do not always include every detail from child processes.

## 4. Warning Mode: Controlling Gradle Warnings

Gradle collects build-related warnings, especially when plugins or scripts use deprecated APIs that risk breaking in future Gradle versions. By default, Gradle usually **aggregates warnings into a summary** at the end of the build instead of printing every occurrence inline.

Syntax: `--warning-mode=all`, `--warning-mode=summary`, `--warning-mode=none`, `--warning-mode=fail`.

| Value | Display | Can fail the build solely from warnings? |
| --- | --- | --- |
| `summary` — **default** | Summary notice at the end of the build if warnings occurred. | No. |
| `all` | Displays every warning individually to trace location/cause. | No. |
| `none` | Suppresses warnings managed by warning mode, including the summary. | No. |
| `fail` | Displays all warnings and fails the build if any warning under this mechanism occurs. | **Yes.** |

When upgrading Gradle or plugins, run:

```bash
./gradlew help --warning-mode=all --console=plain
```

For projects that have resolved warnings and want warnings enforced as a CI quality gate:

```bash
./gradlew build --warning-mode=fail --console=plain
```

The `fail` setting can turn a previously passing build into a failing one; you must proactively keep plugins/scripts compatible and inspect specific warnings. If a test run produces no deprecations or problems, `summary` and `all` may produce identical output: that is normal.

**Gradle warnings and WARN-level logs are two distinct concepts:**

- `--warn` changes the **log level** and can hide lifecycle/info messages.
- `--warning-mode=all` changes **how Gradle-managed warnings (especially deprecations) are presented**, and does not raise all logs to DEBUG/INFO.
- `--warning-mode=fail` does **not** mean every `logger.warn("...")` call inside a task will automatically fail the build.
- `--warning-mode=none` does not disable build failure reporting, nor does it guarantee hiding every WARN line emitted by plugins or applications.

Before enabling `fail` in CI, use `all` to locate warning sources, then upgrade Gradle plugins or fix DSL usage per official guidance. Using `none` to temporarily silence noise can hide critical information needed for the next upgrade.

## 5. Console Mode: Formatting and Progress

Console mode determines how Gradle uses colors, control characters, and progress/status rendering. It is not a log level. Syntax is `--console=<mode>`, with the values supported in current documentation:

| Mode | Rendering | Recommendation |
| --- | --- | --- |
| `auto` — default | Uses color/progress in interactive terminals; falls back to plain when non-interactive. | Default for developers. |
| `plain` | Plain text only, disables color and dynamic progress. | CI, log files, copying/searching/diffing logs. |
| `colored` | Keeps colors while disabling rich status/progress. | When you want color without a dynamic progress bar. |
| `rich` | Forces color and rich progress even in non-interactive terminals; may emit ANSI codes. | Terminals supporting rich UI. |
| `verbose` | Like rich, and also prints task names and outcomes at the LIFECYCLE level. | Tracking which tasks ran, were skipped, or were up-to-date. |

Try:

```bash
./gradlew help --console=auto
./gradlew help --console=plain
./gradlew help --console=colored
./gradlew help --console=rich
./gradlew help --console=verbose
```

If a log-collection environment does not understand rich console output, `rich`/`verbose` can leave ANSI escape sequences or repeated progress lines; `--console=plain` keeps log files clean. When the `NO_COLOR` environment variable is non-empty, Gradle disables color regardless of console mode, though other rich features like progress may still appear.

**`--console=verbose` differs from `--info`:** verbose surfaces task names and outcomes at the lifecycle level; info unlocks technical logs from Gradle and plugins. When analyzing dependency resolution, configuration, or task execution internals, `--info` is the primary tool.

## 6. Combining Options for Real Scenarios

Commands use Linux/macOS syntax; on Windows replace `./gradlew` with `.\gradlew.bat`.

| Scenario | Suggested Command | Explanation |
| --- | --- | --- |
| Normal run | `./gradlew build` | Uses default lifecycle, warning summary, console auto. |
| CI needing clean text | `./gradlew build --console=plain` | Avoids control characters and dynamic progress logs. |
| Unclear task failure | `./gradlew test --stacktrace --console=plain` | Adds stacktrace. |
| Need context before failure | `./gradlew test --info --stacktrace --console=plain` | Combines context logs and trace. |
| Preparing an upgrade | `./gradlew help --warning-mode=all --console=plain` | Lists Gradle warnings to fix. |
| CI enforcing no warnings | `./gradlew build --warning-mode=fail --console=plain` | Fails if any warning-mode warning occurs. |
| Want task outcomes shown | `./gradlew build --console=verbose` | Rich console + task details at lifecycle level. |
| Deep debugging on a trusted machine | `./gradlew build --debug --stacktrace --console=plain` | Heavy logging; control where logs are stored/shared. |

Read errors in order: check `What went wrong` and the failed task; add `--stacktrace` to see the trace; add `--info` when context is needed; reach for `--debug` or `--full-stacktrace` only if the previous two steps are insufficient. For upgrade warnings, use `--warning-mode=all` rather than only raising log level.

### 6.1. Saving Logs to a File While Preserving CI Failures

In Bash, redirect stdout/stderr:

```bash
./gradlew test --info --stacktrace --console=plain > gradle-test.log 2>&1
```

`gradle-test.log` captures both stdout and stderr, and Gradle's exit code remains the shell command's exit code (check immediately with `echo $?`). Watch out for sensitive data, especially at INFO/DEBUG levels; avoid committing logs to the repository.

If you need to both view and save with `tee` in Bash CI:

```bash
set -o pipefail
./gradlew test --stacktrace --console=plain 2>&1 | tee gradle-test.log
```

`pipefail` ensures the pipeline reports failure when Gradle fails. Without it, the shell usually returns `tee`'s exit code and can falsely report success. On Windows PowerShell, use redirection syntax appropriate for your PowerShell version and check the exit code of `gradlew.bat`.

## 7. Default Configuration via gradle.properties

Instead of repeating flags, Gradle lets you set properties in the project's `gradle.properties` or user configuration in `GRADLE_USER_HOME`. **Illustrative** template for a team wanting plain-text logs and full deprecation details:

```properties
org.gradle.logging.level=lifecycle
org.gradle.warning.mode=all
org.gradle.console=plain
org.gradle.logging.stacktrace=all
```

Meanings:

- `org.gradle.logging.level` accepts `quiet`, `warn`, `lifecycle`, `info`, or `debug`.
- `org.gradle.warning.mode` accepts `all`, `summary`, `none`, `fail`.
- `org.gradle.console` accepts `auto`, `plain`, `colored`, `rich`, `verbose`.
- `org.gradle.logging.stacktrace=all` requests a standard stacktrace; `full` requests a full stacktrace. **The word `all` here differs from `--warning-mode=all`**.

You can override for a single run via CLI:

```bash
./gradlew test -Dorg.gradle.logging.level=info -Dorg.gradle.warning.mode=all --console=plain
```

CLI flags tune behavior for the run under investigation. Do not commit `debug` or `full` stacktrace defaults for the entire team because of one bug; excessive logging slows readability and increases data-exposure risk. Consider keeping `lifecycle`/`summary`/`auto` defaults and enabling details only when needed.

## 8. Common Usage Mistakes

| Symptom | Explanation | How to Fix |
| --- | --- | --- |
| Used `--quiet` yet lines still appear | QUIET and ERROR still print; `println` is also typically captured at QUIET | Check log sources and use `logger` at the proper level. |
| Used `--info` yet still missing trace | Log level and stacktrace are independent | Add `--stacktrace`. |
| Used `--debug` and error became harder to spot | Internal noise drowns out the core message | Start with `--stacktrace` + `--info`, move to DEBUG only if needed. |
| `--warning-mode=none` still shows WARN | It is not a filter for all `logger.warn` calls | Distinguish Gradle-managed warnings from WARN log level. |
| `--warning-mode=fail` did not fail on `logger.warn` | Ordinary WARN logs are not necessarily warnings tracked by Gradle warning mode | Check the actual kind of warning being emitted. |
| `--console=verbose` does not show download/dependency details | Verbose formats task output, it does not enable INFO | Also pass `--info`. |
| CI logs contain ANSI escapes and repeated progress | `rich`/`verbose` was enabled in a log-capturing environment | Switch to `--console=plain`. |
| Build started failing after enabling `warning-mode=fail` | Gradle found deprecations/problems previously only reported | Use `--warning-mode=all` and fix warning sources instead of disabling checks. |
| Set properties in `gradle.properties` yet output differs | CLI arguments or user/environment config overrides apply | Inspect actual invocation, `gradle.properties`, and CI config. |

## 9. Exercises and Self-Check

**Exercise 1 — Log levels.** Add `demoLogLevels` from Section 2.1 and run at quiet, lifecycle, info, and debug. Compare each E/Q/W/L/I/D marker. Why does `logger.quiet` still appear in quiet mode?

**Exercise 2 — Stacktraces.** Run `failForStacktrace` twice, with and without `--stacktrace`. Both must fail with `Demo failure for stacktrace`; what does the stacktrace run reveal that the short summary omits?

**Exercise 3 — Warning mode.** Run:

```bash
./gradlew help --warning-mode=summary --console=plain
./gradlew help --warning-mode=all --console=plain
```

If no Gradle-tracked warnings occur, both outputs may look similar. When a real deprecation exists, switch to `all` to find the exact file/config line and check upgrade docs. Do not "manufacture" fake warnings just to force the two modes to differ.

**Exercise 4 — Console.** Compare `auto`, `rich`, and `plain` in a terminal. Then redirect plain output to a file. Why is rich console usually unsuitable for CI logs and pipeline `grep`?

**Exercise 5 — Scenario.** A CI job fails mysteriously and the log contains color escape codes. A sensible first command is `./gradlew test --info --stacktrace --console=plain`. If deprecation warnings appear during an upgrade, add `--warning-mode=all`. Avoid `--debug` in public environments without assessing log-exposure risk.

Quick self-answers:

1. **Does `--info` replace `--stacktrace`?** No: one changes log level, the other prints exception call chains.
2. **Is `--warn` the same as `--warning-mode=all`?** No: one filters log levels, the other controls how Gradle reports warnings.
3. **Does `--warning-mode=fail` block every WARN line printed by an app?** No; it applies only to warnings handled by Gradle's warning mode mechanism.
4. **Does `--console=plain` make tasks faster or change build results?** There is no such guarantee; it primarily changes display formatting.
5. **When should you use `--full-stacktrace`?** When the default stacktrace is insufficient and you accept a very long trace.

## 10. Official Documentation

- Gradle Command-Line Interface (logging flags, warning mode, console): https://docs.gradle.org/current/userguide/command_line_interface.html
- Gradle Logging and Output (log levels, stacktrace properties, DEBUG risks): https://docs.gradle.org/current/userguide/logging.html
- Troubleshooting Builds (reading errors, diagnosing with stacktrace/info): https://docs.gradle.org/current/userguide/troubleshooting.html
- Configuring Build Environment (`gradle.properties`): https://docs.gradle.org/current/userguide/build_environment.html

**Key takeaway:** Choose `--info` to see more execution activity, `--stacktrace` to see exception call paths, `--warning-mode=all` to find compatibility warnings, and `--console=plain` for clean, readable CI logs.