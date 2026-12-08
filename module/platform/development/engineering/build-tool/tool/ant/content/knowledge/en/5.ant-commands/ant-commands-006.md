# Controlling output with -quiet, -verbose, -debug, and -silent

When running Apache Ant, the terminal displays information about the project, targets, tasks, warnings, errors, and the build result. For a small build, the default output level is usually enough to follow along. When a build has many targets or runs in CI, logs can become too long; conversely, when encountering hard-to-reproduce errors, default output may lack enough detail to identify the cause.

Ant provides four command-line options to adjust diagnostic output volume: `-quiet`, `-silent`, `-verbose`, and `-debug`. They change the log level displayed by Ant's default logger. They do not alter dependencies between targets, do not skip tasks, and do not change the build outcome on their own.

## 1. Ant's four output levels

| Option | Short form | Purpose | Typical output |
|---|---|---|---|
| `-quiet` | `-q` | Reduce normal logging | Warnings and errors are still displayed |
| `-silent` | `-S` | Reduce output to minimum | Task output and build failure details |
| `-verbose` | `-v` | Display more detail than default | Target/task execution info and verbose details |
| `-debug` | `-d` | Display deep diagnostic info | Internal debug logs and tracing details |

You can picture verbosity increasing along this scale:

```text
-silent   Only task output and build failure
   ↓
-quiet    Reduced logging; keeps warnings and errors
   ↓
default   Normal level of information
   ↓
-verbose  More execution details
   ↓
-debug    Deepest diagnostic information
```

The diagram illustrates how to pick a log level based on your needs. `-silent` and `-debug` serve very different purposes: one minimizes Ant's own logging, while the other expands logging to investigate issues.

## 2. Using -quiet when you only need results and warnings

`-quiet` asks Ant to reduce the amount of normal terminal output. Warnings and errors are still shown, making this a good choice when the build is already stable and the runner mainly needs to know whether anything requires attention.

```bash
ant -quiet compile
```

You can use the short form:

```bash
ant -q compile
```

When running multiple targets:

```bash
ant -q clean test jar
```

Ant still executes targets and tasks according to declared dependencies. `-quiet` only reduces information printed by the logger; if a task itself writes to standard output or standard error, that output can still appear.

Use `-quiet` when:

- The build runs frequently and default logs make it hard to spot important results.
- You want to trim logs in a CI command while still keeping Ant warnings and errors.
- You are running a familiar target and do not need step-by-step details.

Do not use `-quiet` to hide an error you are investigating. When you need to know which task ran, which property was used, or which files were checked, raise the log level to `-verbose`.

## 3. Using -silent when you want minimal output

`-silent` tells Ant to print only task output and build failure information. This is the quietest log level among the four options covered here.

```bash
ant -silent test
```

Or using the short form:

```bash
ant -S test
```

This option is useful when a task produces output that the runner wants to read without seeing Ant's regular log messages. For example, a task may invoke an external program that prints results to the terminal. `-silent` does not mean blocking every byte written to the terminal; output produced by tasks or child processes can still appear.

`-silent` can also suppress Ant warnings that operators need to see. Therefore, only use this level when you already know which tasks produce output and have a clear reason to hide regular logs. In pipelines that need warnings preserved for diagnostics, `-quiet` is usually more appropriate.

## 4. Using -verbose to view execution details

`-verbose` tells Ant to display more information than the default level. This level is useful when you want to see how targets and tasks are being executed, or observe extra details not shown in default mode.

```bash
ant -verbose compile
```

Short form:

```bash
ant -v compile
```

When a target has multiple steps, verbose logs help trace execution and identify which step ran right before the build failed. It is also helpful when learning a new build script or verifying that Ant follows the expected dependencies.

For example, if you invoke:

```bash
ant -verbose jar
```

Ant runs `jar`'s dependencies first and then executes the `jar` target. Verbose logging provides extra detail during this process. It does not turn `jar` into a different target and does not skip steps like compile or test.

Use `-verbose` when:

- You need to know which targets Ant traversed.
- You want to see why a task ran or why a step did not produce the expected output.
- You need more context before deciding whether to enable debug logging.

If verbose logs still do not reveal the cause, switch to `-debug`.

## 5. Using -debug for deep troubleshooting

`-debug` tells Ant to print detailed diagnostic information. Logs may include additional details about project configuration, property handling, task loading, classpath, and internal build activity. Exact content depends on the Ant version, active logger, and executed tasks.

```bash
ant -debug test
```

Short form:

```bash
ant -d test
```

Use `-debug` when normal or verbose logs have already proven insufficient to find the root cause. Appropriate scenarios include:

- Ant fails to load a task or extension library.
- A property or path expands to an unexpected value.
- A classpath is missing entries or encounters class-loading issues.
- The build fails in a complex step and needs more data to pinpoint the failure.

Debug logs are typically long. Identify the failing target, save the log, and search for the first error message along with the lines right before it. Subsequent errors may simply be consequences of the initial failure.

Debug logs can also expose internal paths, configuration values, or data printed by tasks. Before sharing logs outside your team, inspect and redact any sensitive information.

## 6. Comparing with the same target

To see the difference, run the same build command while changing only the output option:

```bash
ant test
ant -quiet test
ant -silent test
ant -verbose test
ant -debug test
```

All five commands invoke the `test` target. If `test` depends on `compile`, Ant still compiles before running tests in all five cases. What changes is how much information the logger displays.

| Situation | Option to try first | Reason |
|---|---|---|
| Normal build run | No extra option | Default level balances information and log length |
| Too much log noise, but warnings still needed | `-quiet` | Reduces normal messages while keeping warnings and errors |
| Only want task output and build failure | `-silent` | Minimizes Ant logging |
| Need to trace execution flow | `-verbose` | Provides extra context on targets and tasks |
| Still cannot find cause after checking verbose | `-debug` | Adds deep diagnostic information |

There is no need to enable `-debug` for every build. Higher log levels generate much more data, making relevant messages harder to locate if you do not yet know what to look for.

## 7. Writing logs to a file for review

When verbose or debug logs are too long, you can redirect command output to a file for searching and saving as diagnostic evidence.

In Bash or Windows Command Prompt:

```bash
ant -debug test > ant-debug.log 2>&1
```

In PowerShell:

```powershell
ant -debug test *> ant-debug.log
```

You can then search for keywords such as `BUILD FAILED`, target names, task names, or compiler error messages. Shell output redirection is independent of Ant's log option: `-debug` controls the log level Ant produces, while `>` or `*>` controls where the shell writes output streams.

If you want to keep normal logs for daily runs and only generate debug logs on failure, re-run the exact target with `-debug` after recording the command and properties used. For errors that occur only in a specific environment, preserve the relevant build parameters so the investigation stays reproducible.

## 8. Distinguishing Ant logs from task output

These options primarily control the message level of Ant's logger. A task can also write directly to the console or launch a subprocess with its own output. Therefore, `-quiet` or `-silent` does not guarantee a completely empty terminal.

Example of a task invoking a Java program:

```xml
<target name="run" depends="compile">
    <java classname="com.example.App"
          fork="true"
          failonerror="true">
        <classpath>
            <pathelement location="build/classes"/>
        </classpath>
    </java>
</target>
```

Messages written by Ant about running the target/task are governed by the log level. Text printed by the `App` program is output from the invoked program and may still appear when using `-quiet` or `-silent`.

In addition, if the project configures a custom logger with the `-logger` option, or registers custom listeners, message formatting and handling can differ from the default logger. When observed output does not match expectations, check the build's logger configuration before concluding that the command-line option does not work.

## 9. Workflow for choosing a log level during troubleshooting

You can apply a short workflow to avoid generating logs larger than necessary:

1. Run the target at the default level to determine whether the build succeeds and record the error message.
2. If logs are too long during normal runs, try `-quiet`; if you only want task output and build failure details, consider `-silent`.
3. If it is unclear which steps Ant executed, re-run with `-verbose`.
4. If verbose lacks sufficient detail, re-run the target with `-debug` and save the log to a file.
5. Find the first error, inspect the log lines right before it, and cross-reference the corresponding target/task in `build.xml`.
6. After fixing the root cause, re-run tests or the affected target at an appropriate log level to confirm the result.

Do not change dependencies between targets just to shorten logs. Output is controlled via command-line options; build order must still be described in `depends` and the target structure.

## 10. Practice exercises

Create a build script with targets `init`, `compile`, `test`, `jar`, `clean`, and an aggregate target `build`. Then complete the exercises:

| Exercise | Command or action | What to observe |
|---|---|---|
| 1. Default level | `ant build` | Normal logs and build result |
| 2. Quiet | `ant -q build` | Reduced logs while warnings/errors remain |
| 3. Silent | `ant -S test` | Only task output and build failure info |
| 4. Verbose | `ant -v compile` | More detailed execution info |
| 5. Debug | `ant -d test` | Deeper diagnostic info |
| 6. Save log | `ant -debug test > ant-debug.log 2>&1` | Can open and search the saved log |
| 7. Compare results | Run the same target at different levels | Targets and build outcome do not change just because of log level |

To verify error propagation, intentionally create a failing test and run `ant -q build` and `ant -d build`. Observe whether the build reports failure in both runs. Log levels must never turn a failing test into a passing build.

After the practice exercises, learners should be able to pick the right log level for three goals: daily builds, trimming log length, and investigating hard bugs. They should also be able to explain why task output can still appear when Ant is in `-quiet` or `-silent` mode.
