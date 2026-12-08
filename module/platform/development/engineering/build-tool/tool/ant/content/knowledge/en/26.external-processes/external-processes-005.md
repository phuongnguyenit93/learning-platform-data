# Controlling `timeout`, `failonerror`, and `failifexecutionfails`

Apache Ant can invoke external programs using the `<exec>` task, such as native compilers, packaging tools, deployment scripts, or data-checking programs. When calling an external process, the build must handle three distinct situations: the program runs too long, the program runs and returns an error code, and Ant cannot launch the program in the first place.

Three key attributes of `<exec>` handle these situations:

- `timeout`: limits how long the process is allowed to run.
- `failonerror`: determines whether the build stops when the program exits with an error code.
- `failifexecutionfails`: determines whether the build stops when Ant cannot launch the executable.

Understanding the difference between a launch error and an error returned by the program ensures the build file reacts properly: a missing mandatory tool must fail the build, while an optional tool can be skipped according to project policy.

## 1. Calling External Programs with `<exec>`

A basic invocation specifies the program via `executable` and passes each argument using an `<arg>` element:

```xml
<target name="generate-report">
    <exec executable="report-generator"
          dir="${basedir}"
          failonerror="true">
        <arg value="--input"/>
        <arg value="data/input.csv"/>
        <arg value="--output"/>
        <arg value="build/report.html"/>
    </exec>
</target>
```

`executable` contains only the program's name or path. Arguments are declared separately in the exact order the program requires. `dir` sets the working directory of the child process; if omitted, the execution directory depends on the launcher and project mechanism. Explicitly specify `dir` when the program uses relative paths.

Do not combine the entire command and arguments into a single space-separated string. The `<exec>` task does not run commands through a shell by default, so characters like `*`, `>`, `|`, `&&`, or environment variables are not automatically interpreted by a shell. If shell features are required, invoke a shell explicitly and pass scripts/arguments according to operating system rules.

Example running a batch file on Windows:

```xml
<exec executable="cmd" dir="${basedir}" failonerror="true">
    <arg value="/c"/>
    <arg value="scripts\build-native.bat"/>
    <arg value="release"/>
</exec>
```

On Windows, `.bat` or `.cmd` files usually need to be invoked through `cmd /c`. If the executable is not found, check `PATH` or pass an absolute path to the program.

## 2. Distinguishing the Two Types of Errors

An external process can fail at two different stages:

| Situation | Example | Controlling Attribute |
|---|---|---|
| Cannot launch the program | Executable not found, missing execute permission, wrong path, or OS refuses to create process | `failifexecutionfails` |
| Program ran but reported an error | Program returns a non-zero exit code according to its convention | `failonerror` |

`failifexecutionfails` defaults to `true`. When Ant cannot create the process, the build stops with a `BuildException`. Set to `false` if the program is truly optional and failing to launch it should not fail the build.

`failonerror` defaults to `false`. When the program has run and returned an error code, Ant does not stop the build solely for that return code by default. Set to `true` to turn the program's error code into a failure of the current target.

These two attributes do not replace each other. If the executable does not exist, `failonerror` does not resolve the problem because the program never ran to return an exit code. Conversely, if the program launched successfully but returned code `1`, `failifexecutionfails` does not decide that outcome.

## 3. Stopping the Build When a Program Returns an Error Code: `failonerror`

When a command is a mandatory step of the build, set `failonerror="true"`:

```xml
<target name="compile-native">
    <exec executable="native-compiler"
          dir="${basedir}"
          failonerror="true">
        <arg value="-O2"/>
        <arg value="-o"/>
        <arg value="build/native/app"/>
        <arg value="src/native/main.c"/>
    </exec>
</target>
```

If the compiler exits with an error code, the task throws a `BuildException` and the target does not proceed to tasks after it. This is the right choice when downstream artifacts depend on the program's result.

If left as `failonerror="false"` (the default), Ant ignores the error return code and continues. That is useful when the build wants to collect results first and decide afterward, but very dangerous without a subsequent check: the build could report success even though the tool failed.

## 4. Capturing the Exit Code with `resultproperty`

When custom logic is needed to handle exit codes, use `resultproperty`. This attribute writes the process's return code into an Ant property. It is useful when `failonerror="false"`, because with `failonerror="true"`, any error code causes the task to stop before the build can process it further.

```xml
<target name="run-check">
    <exec executable="quality-checker"
          dir="${basedir}"
          failonerror="false"
          failifexecutionfails="true"
          resultproperty="quality.exit">
        <arg value="--strict"/>
        <arg value="src"/>
    </exec>

    <condition property="quality.succeeded">
        <equals arg1="${quality.exit}" arg2="0"/>
    </condition>

    <fail unless="quality.succeeded"
          message="Quality checker failed with exit code ${quality.exit}"/>
</target>
```

Processing flow:

1. Ant launches `quality-checker`.
2. The task does not stop immediately when the program returns an error code because `failonerror="false"`.
3. Ant saves the return code into `quality.exit`.
4. The condition sets `quality.succeeded` if the return code equals `0`.
5. The `<fail>` task stops the target if the success property is not set.

This approach allows extra steps for writing logs, saving reports, or classifying exit codes before deciding whether the build should fail. Remember that Ant properties are immutable: do not set `quality.exit` or `quality.succeeded` beforehand if you want the task/condition to assign values during this run.

If the process times out, Ant sets the execution result to `-1`. With `failonerror="false"`, this code can be stored in `resultproperty`; the condition checking equality with `0` will not succeed, and the target still fails at the `<fail>` step.

## 5. Limiting Time with `timeout`

The `timeout` attribute specifies the maximum time the process is allowed to run, in milliseconds. When time expires and the program has not finished, Ant terminates the child process and logs a message.

```xml
<target name="run-integration-checks">
    <exec executable="integration-checker"
          dir="${basedir}"
          timeout="120000"
          failonerror="true"
          failifexecutionfails="true">
        <arg value="--suite"/>
        <arg value="integration"/>
    </exec>
</target>
```

`timeout="120000"` equals two minutes. If the process does not finish within that time, Ant stops it and receives result code `-1`. With `failonerror="true"`, the build fails. If `failonerror="false"`, the error code may be ignored unless recorded with `resultproperty` and checked afterward.

Omitting `timeout` means the task sets no time limit. For commands that might hang due to network connections, waiting for a response, or deadlocks, set an appropriate timeout so the build is not held indefinitely.

### Choosing an Appropriate Timeout

A timeout that is too short can stop a valid step when CI is downloading dependencies or the build machine is under heavy load. A timeout that is too long lets a hung error occupy a worker unnecessarily. Choose values based on normal runtime and variance margins:

| Command Type | Example Initial Limit |
|---|---:|
| Quick check or file formatting | 10–30 seconds |
| Small native compilation | 1–3 minutes |
| Integration testing | 2–10 minutes |
| Downloading or processing large data | Per SLA and data size |

The numbers above are only starting points. Measure actual project runtimes and adjust for the CI environment. If a process has high variance in duration, split it into smaller steps to set tighter timeouts.

## 6. Controlling Launch Failures: `failifexecutionfails`

By default `failifexecutionfails="true"`. If Ant cannot create the process—for instance, the executable does not exist or the OS refuses execution—the build fails immediately:

```xml
<exec executable="required-tool"
      failifexecutionfails="true"
      failonerror="true">
    <arg value="--version"/>
</exec>
```

This is the right configuration for mandatory tools. If the tool is missing, the build cannot fulfill its goal properly and should stop early.

For optional tools, you can set `failifexecutionfails="false"`:

```xml
<exec executable="optional-linter"
      failifexecutionfails="false"
      failonerror="false">
    <arg value="src"/>
</exec>
```

If `optional-linter` cannot launch, Ant logs a warning and continues. If the program runs but returns an error code, `failonerror="false"` also allows the build to continue. Clearly distinguish this as a policy for skipping optional tools; do not use this configuration for compilers, test runners, or mandatory artifact-creating tools.

When you need to know whether a tool is available before invoking it, check the executable path with a condition or configure the environment beforehand. `failifexecutionfails="false"` only lets execution continue when the program cannot be run; it does not automatically populate a property explaining why the executable was absent.

## 7. Combining All Three Attributes in One Command

A mandatory command often needs both a timeout and both explicit failure policies:

```xml
<target name="generate-artifact">
    <exec executable="artifact-generator"
          dir="${basedir}"
          timeout="90000"
          failonerror="true"
          failifexecutionfails="true">
        <arg value="--source"/>
        <arg value="src"/>
        <arg value="--destination"/>
        <arg value="build/generated"/>
    </exec>

    <echo message="Artifact generation completed"/>
</target>
```

Outcomes of this configuration:

| Event | Result |
|---|---|
| `artifact-generator` not found or process cannot be created | `failifexecutionfails=true` fails the build |
| Program runs longer than 90 seconds | Ant stops the process; result is `-1`; `failonerror=true` fails the build |
| Program exits with an error code | `failonerror=true` fails the build |
| Program finishes successfully | Task completes and `<echo>` executes |

Setting both `failonerror` and `failifexecutionfails` to `true` is usually the safe choice for mandatory commands. `timeout` adds a time limit in case the program never finishes.

## 8. Writing output and error for Diagnostics

When a process fails, stdout and stderr logs usually help identify the root cause. `<exec>` can write both streams to separate files:

```xml
<target name="run-compiler">
    <mkdir dir="build/logs"/>

    <exec executable="native-compiler"
          dir="${basedir}"
          timeout="60000"
          failonerror="true"
          failifexecutionfails="true"
          output="build/logs/compiler.stdout.log"
          error="build/logs/compiler.stderr.log">
        <arg value="--version"/>
    </exec>
</target>
```

`output` specifies the file receiving stdout; `error` specifies the file receiving stderr. You can use `append="true"` if you want to append output to an existing file rather than overwriting it. If using `outputproperty` or `errorproperty`, Ant stores stream content in properties; these properties are also immutable, so they are unsuitable for accumulating output across multiple invocations.

If only `outputproperty` is set without redirecting stderr separately, stderr may be merged into the output property content. When clear error analysis is needed, separate both streams using `error` or `errorproperty`.

## 9. `spawn` and Its Limitations

The `spawn="true"` attribute tells Ant to launch the program and immediately return control, without waiting for the process to finish. This fits a background program whose result the build does not need to wait for, such as opening a local service for later manual operations.

```xml
<exec executable="local-preview-server" spawn="true">
    <arg value="--directory"/>
    <arg value="build/site"/>
</exec>
```

When using `spawn`, Ant does not log the process's output, and `input`, `output`, `error`, and `resultproperty` settings do not work. Because Ant does not wait for the process to finish, the task also cannot rely on the final exit code to decide success or failure. `spawn` is unsuitable when `timeout`, `failonerror`, or execution results must be controlled.

If the build must verify that a server is ready, use a separate start/health-check mechanism and wait for the check to succeed before continuing. Do not treat a `spawn` task returning as proof that the background process started properly.

## 10. Example Handling an Optional Tool

Suppose a project has an optional image optimizer tool. When the tool is not installed, the build still creates the package; when the tool is present and runs, the build captures the exit code so it can warn or fail according to policy:

```xml
<target name="optimize-images">
    <exec executable="image-optimizer"
          dir="${basedir}"
          timeout="45000"
          failifexecutionfails="false"
          failonerror="false"
          resultproperty="image.optimizer.exit"
          output="build/logs/image-optimizer.log">
        <arg value="--input"/>
        <arg value="src/images"/>
        <arg value="--output"/>
        <arg value="build/site/images"/>
    </exec>

    <condition property="image.optimizer.succeeded">
        <equals arg1="${image.optimizer.exit}" arg2="0"/>
    </condition>

    <echo message="Image optimizer exit code: ${image.optimizer.exit}"/>
</target>
```

This example demonstrates avoiding build failure when a tool cannot launch or when it returns an error code. If `resultproperty` is not set because the executable could not launch, the property may not exist; do not assume every call yields an exit code. In a production pipeline, if you need to clearly distinguish "not installed" from "ran but failed", check for the executable's presence beforehand or split targets conditionally based on tool availability.

If image optimization is mandatory for a release, change `failifexecutionfails` and `failonerror` to `true` so packages are not released when the optimization step fails to complete.

## 11. Common Pitfalls and Troubleshooting

1. **Build does not stop even though the program returned an error code.** `failonerror` defaults to `false`. Set `failonerror="true"` or use `resultproperty` and inspect the exit code.
2. **Build stops because executable was not found.** Check `PATH`, execute permission, path, and working directory. For mandatory tools, keep `failifexecutionfails="true"`; for optional tools, consider `false`.
3. **Process runs forever without finishing.** Set `timeout` in milliseconds. Inspect logs and why the program hung before increasing `timeout`.
4. **Timeout occurs yet the build continues.** On timeout, the process is stopped and the result is `-1`. If `failonerror="false"`, the task does not fail automatically; enable `failonerror` or inspect `resultproperty`.
5. **Using `resultproperty` yet property is missing.** This attribute is only populated when the process actually runs and yields a result; if Ant cannot launch the program and `failifexecutionfails="false"`, there is no normal exit code to store.
6. **Arguments containing spaces get split incorrectly.** Use separate `<arg value="..."/>` or `<arg file="..."/>` elements instead of joining all arguments into one command string.
7. **Using `|`, `>`, or `&&` does not work.** `<exec>` does not run through a shell by default. Invoke `cmd /c` on Windows or an appropriate shell on Unix when shell syntax is genuinely needed.
8. **Cannot read output when `spawn=true`.** Ant does not log output of spawned processes and does not activate `input`/`output`/`error`/`result` settings. Remove `spawn` if results must be observed.
9. **Log gets overwritten on each run.** By default, output files are overwritten. Use `append="true"` if appending logs is desired, or generate separate log names per build.
10. **Using `<exec>` to run a Java class.** If the goal is running a Java class or JAR, consider the `<java>` task because it understands classpaths, JVM arguments, and dedicated Java options.

## 12. Workflow for Choosing an Execution Policy

When adding an external command to a build file, decide in order:

1. Determine whether the executable is mandatory for the build or merely an optional utility.
2. If mandatory, keep `failifexecutionfails="true"`; only set `false` when a missing executable is acceptable.
3. Determine whether a non-zero exit code means the build step failed. If so, set `failonerror="true"`.
4. If custom logic is needed to handle exit codes, use `failonerror="false"` with `resultproperty` and check the property via a condition.
5. Set `timeout` for commands at risk of hanging; remember the unit is milliseconds.
6. Write stdout and stderr to logs when error diagnostics are needed.
7. Only use `spawn="true"` when the build does not need to wait for completion, output, or exit code.
8. Test the command on the exact operating system, working directory, and CI environment where the build will run.

## References

- [Apache Ant Manual — Exec Task](https://ant.apache.org/manual/Tasks/exec.html): `timeout`, `failonerror`, `failifexecutionfails`, `resultproperty`, `spawn`, arguments, and output redirection.
- [Apache Ant API — ExecTask](https://ant.apache.org/manual/api/org/apache/tools/ant/taskdefs/ExecTask.html): description of setters and how the task controls processes.
- [Apache Ant Manual — Java Task](https://ant.apache.org/manual/Tasks/java.html): appropriate choice when running Java classes or JARs rather than a general executable.
