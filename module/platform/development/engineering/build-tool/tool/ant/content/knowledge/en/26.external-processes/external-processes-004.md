# Capturing output, error, resultproperty, and Redirection with redirector

When Apache Ant calls an external program using the `<exec>` task, that program can produce three different kinds of results: data written to **standard output (stdout)**, messages written to **standard error (stderr)**, and an **exit code** indicating how the process terminated. These three result types serve different purposes, so they need to be captured and handled properly.

Ant provides attributes such as `output`, `error`, `outputproperty`, `errorproperty`, and `resultproperty` to save results. When more complex redirection configuration is needed, you can use the nested `<redirector>` element. Understanding the difference between `output`, `error`, and `resultproperty` helps the buildfile both preserve diagnostic logs and accurately decide when a target must fail.

## 1. Three Output Channels of an External Process

A command-line program typically communicates with its caller through three channels:

| Channel | Name | Role | Example |
|---|---|---|---|
| Standard output stream | stdout | Primary data or output produced by the program | File lists, JSON, tool version |
| Standard error stream | stderr | Warnings, diagnostics, or error messages | Config warnings, stack traces, connection errors |
| Exit code | exit code | Numeric value returned by the program on exit | `0` usually indicates success; non-zero usually indicates failure |

Example running an inspection command:

```bash
tool --version
```

The program might print the version to stdout and return exit code `0`. Another command might print an error message to stderr and return exit code `2`. There are also cases where a program prints a warning to stderr while still returning `0`; having data on stderr does not automatically mean the process failed.

Therefore, do not conflate the three concepts:

- `output`/`outputproperty` collects stdout.
- `error`/`errorproperty` collects stderr.
- `resultproperty` collects the process exit code.

## 2. Calling External Programs with the exec Task

The `<exec>` task launches a program outside Ant. Example:

```xml
<exec executable="java" failonerror="true">
    <arg value="-version"/>
</exec>
```

`executable` names the program to run. Arguments are passed with `<arg>` elements. Separating program and arguments allows Ant to pass each argument separately, avoiding many quoting bugs when paths contain spaces.

Some commonly used attributes of `<exec>`:

| Attribute | Purpose |
|---|---|
| `executable` | Program to launch |
| `dir` | Working directory of the process |
| `output` | File receiving stdout |
| `error` | File receiving stderr |
| `outputproperty` | Property receiving stdout content |
| `errorproperty` | Property receiving stderr content |
| `resultproperty` | Property receiving the exit code |
| `failonerror` | Fails the task/build when the process returns a non-zero exit code |
| `failifexecutionfails` | Fails the task if Ant cannot launch the process |
| `append` | Appends to output/error files instead of overwriting |
| `logError` | Controls whether redirected stderr is included in Ant's log |
| `timeout` | Maximum wait time for the process, in milliseconds |
| `input` | File used as stdin for the process |
| `inputstring` | String used as stdin for the process |
| `spawn` | Launches the process detached from Ant without waiting for the result in the normal way |

The `<exec>` task does not automatically run commands through a shell on every operating system. If you need pipes, shell-expanded wildcards, or special shell syntax, you must invoke the corresponding shell explicitly; doing so usually makes the buildfile platform-dependent. For simple commands, use `executable` along with `<arg>` elements.

### 2.1. Using arg to Pass Arguments

Example calling Git with a specific working directory:

```xml
<exec executable="git" dir="${basedir}" failonerror="true">
    <arg value="status"/>
    <arg value="--short"/>
</exec>
```

Each `<arg value="..."/>` corresponds to one argument. If an argument contains spaces, `value` preserves it as a single argument:

```xml
<arg value="--message"/>
<arg value="Release candidate 1"/>
```

Do not add quotes yourself around `Release candidate 1` in the `arg` value; Ant passes that string as a single argument. Embedding quotes manually can cause quotes to become literal characters in the argument.

## 3. Redirecting stdout to a File with output

The `output` attribute specifies the file that receives the process's stdout content.

Example:

```xml
<mkdir dir="build/logs"/>

<exec executable="git"
      output="build/logs/git-version.out"
      failonerror="true">
    <arg value="--version"/>
</exec>
```

Ant writes stdout to `build/logs/git-version.out`. In the `git --version` example, the command usually prints the version string to stdout. A destination file is suitable when:

- Output is long or multi-line.
- You want to save logs as a CI artifact.
- You need to open and search the content after the build finishes.
- You do not want to keep a large amount of content in an Ant property.

If the program writes nothing to stdout, the output file may be empty or whether the file is created depends on the redirector configuration. If the workflow always requires an empty file to indicate a run occurred, check the redirector's `createemptyfiles` attribute.

## 4. Redirecting stderr to a File with error

The `error` attribute specifies the file that receives stderr.

```xml
<exec executable="tool"
      output="build/logs/tool.out"
      error="build/logs/tool.err"
      failonerror="false">
    <arg value="validate"/>
</exec>
```

In the example:

- stdout is written to `tool.out`.
- stderr is written to `tool.err`.
- The task does not fail automatically just because the process returns a non-zero exit code, because `failonerror="false"`.

Saving the two streams separately makes diagnostics easier. Some programs write normal progress messages to stderr as well, so inspect the exit code to determine success or failure rather than only checking whether the `.err` file has content.

### 4.1. When You Want to Include stderr in Ant's Log

The `logError` attribute controls whether stderr is included in Ant's log when output/error is redirected. Example:

```xml
<exec executable="tool"
      error="build/logs/tool.err"
      logError="true">
    <arg value="check"/>
</exec>
```

When enabled, stderr is still sent to the configured destination and is also written to Ant's log according to the task's mechanism. This is useful when you want to keep a separate error file while still seeing warnings in the CI console.

Do not enable verbose logging for programs that might print secrets, access tokens, or sensitive data to stderr.

## 5. Appending with append

By default, when the redirector writes to a file, old content may be replaced. The `append="true"` attribute requests appending to the end of an existing file.

Example:

```xml
<exec executable="tool"
      output="build/logs/validation.log"
      error="build/logs/validation-error.log"
      append="true">
    <arg value="validate"/>
</exec>
```

Appending is suitable when multiple invocations need to contribute to the same log within a single build run. However, consider the following:

- If old logs are not deleted, the file may contain data from multiple build runs.
- Growing logs can make CI artifact storage overly heavy.
- When multiple processes write to one file simultaneously, line ordering can become unpredictable.
- Create a fresh log per build or delete files before starting if you want independent results.

Example deleting logs before running:

```xml
<target name="prepare-tool-logs">
    <mkdir dir="build/logs"/>
    <delete file="build/logs/validation.log" quiet="true"/>
    <delete file="build/logs/validation-error.log" quiet="true"/>
</target>
```

Then the target invoking `<exec>` depends on `prepare-tool-logs`.

## 6. Capturing stdout into a Property with outputproperty

The `outputproperty` attribute saves stdout into an Ant property instead of writing it to a file.

```xml
<exec executable="git"
      outputproperty="git.version.output"
      failonerror="true">
    <arg value="--version"/>
</exec>

<echo message="Captured output: ${git.version.output}"/>
```

A property is suitable when output is short and needed immediately in subsequent build steps, for example:

- Reading a version value.
- Collecting an environment identification string.
- Saving the result of a short query command.
- Displaying information in the Ant log.

Do not use properties to hold very large logs. Properties live in memory and are not freely updatable storage.

### 6.1. Ant Properties Are Immutable

Standard Ant properties are assigned only on the first definition. If `git.version.output` already has a value, a subsequent invocation cannot overwrite it using `outputproperty` with the same name.

For example, if a target is called multiple times within the same project using the same `outputproperty="tool.output"`, the property may continue holding the result from the first assignment. Do not assume `outputproperty` acts like a variable that updates after every execution.

If you need to save multiple results, use a separate file per invocation, distinct property names, or another suitable data-storage mechanism. Dynamic properties keyed by a known identifier can be used when the build structure permits.

## 7. Capturing stderr into a Property with errorproperty

`errorproperty` stores stderr content in a property:

```xml
<exec executable="tool"
      outputproperty="tool.stdout"
      errorproperty="tool.stderr"
      failonerror="false">
    <arg value="inspect"/>
</exec>
```

After the process finishes, you can use the properties in logs or build conditions:

```xml
<echo message="Tool stdout: ${tool.stdout}"/>
<echo message="Tool stderr: ${tool.stderr}"/>
```

`outputproperty` and `errorproperty` are not places to store the exit code. They hold the text content of the two streams. The exit code must be captured using `resultproperty`.

Do not print the entire stderr to the console if it may contain sensitive data. In CI, save restricted-access log files instead of putting content into a property and echoing it to the screen.

## 8. Capturing the Exit Code with resultproperty

`resultproperty` stores the exit code returned by the process when it terminates.

```xml
<exec executable="tool"
      resultproperty="tool.exit.code"
      failonerror="false">
    <arg value="validate"/>
</exec>

<echo message="Tool exit code: ${tool.exit.code}"/>
```

Common convention:

- `0`: the command completed successfully.
- Non-zero: the command reported another status, usually an error or special condition.

Specific exit codes depend on the program. Some tools use different codes to indicate syntax errors, input errors, warnings promoted to errors, or a "findings detected" status. Read the program's documentation to understand the meaning of each code.

### 8.1. How Does resultproperty Differ from outputproperty?

| Attribute | Stored Value | Example |
|---|---|---|
| `outputproperty` | stdout content | `"Found 12 files"` |
| `errorproperty` | stderr content | `"Warning: deprecated option"` |
| `resultproperty` | Numeric exit code / string representing a number | `0`, `1`, `2` |

Do not use `resultproperty` to store error messages. Conversely, do not infer the exit code solely from whether `outputproperty` is empty.

## 9. Distinguishing failonerror and failifexecutionfails

These two attributes control two different situations.

### 9.1. failonerror

`failonerror` decides whether the task fails when the process ran to completion but returned a non-zero exit code.

```xml
<exec executable="tool" failonerror="true">
    <arg value="validate"/>
</exec>
```

When the process returns a non-zero code, Ant throws a build error and the target fails. This is the right option when any non-zero code must block the build.

By default `failonerror` is `false`, so if not enabled, a process can return a non-zero code and the target still continues. If you want to decide yourself based on specific codes, leave `failonerror="false"` and use `resultproperty`.

### 9.2. failifexecutionfails

`failifexecutionfails` controls whether Ant fails if it cannot launch the process. For example:

- Executable not found.
- Missing execute permission.
- Unable to create process due to an environment error.

By default this attribute is `true`. It is independent of `failonerror`: the program must be able to launch before there is an exit code to check.

Example:

```xml
<exec executable="tool"
      failifexecutionfails="true"
      failonerror="false"
      resultproperty="tool.exit.code">
    <arg value="inspect"/>
</exec>
```

In the example, Ant will report an error if it cannot launch `tool`; however, if `tool` launches and returns a non-zero code, the task does not fail on its own because `failonerror` is `false`. The buildfile can inspect `tool.exit.code` to decide the next step.

## 10. Checking resultproperty with condition and fail

When you need to handle exit codes with custom rules, you can use `condition` and `fail`.

Example: accept only code `0`, while any other code fails the build with a message containing log paths:

```xml
<target name="validate-external-tool">
    <exec executable="tool"
          dir="${basedir}"
          failonerror="false"
          resultproperty="validation.exit.code"
          output="build/logs/validation.out"
          error="build/logs/validation.err">
        <arg value="validate"/>
    </exec>

    <condition property="validation.failed">
        <not>
            <equals arg1="${validation.exit.code}" arg2="0"/>
        </not>
    </condition>

    <fail if="validation.failed"
          message="External validation failed. See build/logs/validation.out and validation.err."/>
</target>
```

This target executes in the following sequence:

1. Runs the tool with `failonerror="false"` so Ant does not stop immediately upon receiving a non-zero code.
2. Writes stdout and stderr to two separate files.
3. Saves the exit code in `validation.exit.code`.
4. Uses `condition` to set the `validation.failed` property if the code is not `0`.
5. Uses `fail` to stop the build with a message pointing to the log locations.

In this example, if the executable cannot be launched, the default `failifexecutionfails` still causes the task to fail immediately. The condition check handles the case where the program ran and returned an exit code.

### 10.1. Accepting Specific Special Exit Codes

Suppose a tool uses:

- `0`: no findings.
- `1`: findings requiring review, but not a runtime error.
- `2`: input error or execution failure.

The buildfile can accept `0` and `1`, and fail only on `2` or other codes. Example:

```xml
<exec executable="scanner"
      failonerror="false"
      resultproperty="scanner.exit.code"
      output="build/logs/scanner.out"
      error="build/logs/scanner.err">
    <arg value="scan"/>
</exec>

<condition property="scanner.fatal">
    <not>
        <or>
            <equals arg1="${scanner.exit.code}" arg2="0"/>
            <equals arg1="${scanner.exit.code}" arg2="1"/>
        </or>
    </not>
</condition>

<fail if="scanner.fatal"
      message="Scanner could not complete. See build/logs/scanner.err."/>
```

Only apply this rule when the scanner's documentation confirms that code `1` is an acceptable status. Do not guess the meaning of a program's exit codes.

## 11. Redirection Using Nested redirector

Attributes like `output`, `error`, `input`, `outputproperty`, `errorproperty`, and encodings are common ways to configure redirection. When you need to group these settings into a clear configuration or use additional capabilities, tasks supporting redirection can accept a nested `<redirector>` element.

Example:

```xml
<exec executable="tool" failonerror="false">
    <arg value="validate"/>

    <redirector output="build/logs/tool.out"
                error="build/logs/tool.err"
                append="false"
                logError="true"
                outputEncoding="UTF-8"
                errorEncoding="UTF-8"/>
</exec>
```

`redirector` gathers stream redirection settings into a dedicated element. It can configure stdout/stderr destinations, stdin sources, append mode, and encodings. Exact supported attributes depend on the task and Ant version; check the documentation for the task you are using.

### 11.1. When to Use Direct Attributes vs. redirector?

| Configuration Style | Suitable When |
|---|---|
| Direct attributes on `<exec>` | Only one or two output/error paths or simple properties are needed |
| Nested `<redirector>` | Multiple redirection options, encodings, or complex input/output need to be grouped |
| `outputproperty`/`errorproperty` | Short output needed in build logic |
| `output`/`error` | Long output needed to be saved as log files |

You do not need `redirector` for every command. For a simple task, direct attributes are easier to read. When redirection settings are lengthy, a nested element clarifies the boundary between process arguments and data collection.

### 11.2. Encoding of output and error

If the program emits UTF-8 text, configure the corresponding encodings so Ant decodes and writes content properly:

```xml
<exec executable="tool" failonerror="false">
    <arg value="report"/>
    <redirector output="build/logs/report.out"
                error="build/logs/report.err"
                outputEncoding="UTF-8"
                errorEncoding="UTF-8"/>
</exec>
```

Encodings must match the encoding actually emitted by the program. If the tool uses a different encoding, arbitrarily setting UTF-8 can corrupt Vietnamese diacritics or non-ASCII characters.

## 12. Passing stdin to a Process with input and inputstring

Redirector does not handle only output. You can supply input data to a process via:

- `input`: reads stdin from a file.
- `inputstring`: sends a string as stdin.

Example using an input file:

```xml
<exec executable="processor" failonerror="true">
    <arg value="--stdin"/>
    <redirector input="config/input.txt"
                output="build/logs/processor.out"
                error="build/logs/processor.err"/>
</exec>
```

Example using an input string:

```xml
<exec executable="processor" failonerror="true">
    <arg value="--stdin"/>
    <redirector inputstring="name=inventory&#10;mode=release&#10;"
                output="build/logs/processor.out"
                error="build/logs/processor.err"/>
</exec>
```

`inputstring` is useful for small data. For multi-line or large data, use an input file to avoid embedding long content in the buildfile.

Do not pass passwords or secrets directly via `inputstring` if the buildfile, logs, or processes could expose that data. Use an appropriate secret mechanism and limit logging.

### 12.1. Choose Only One stdin Source

`input` and `inputstring` both describe the standard input data source. Choose one approach per execution for a clear configuration. If the program does not need stdin, do not declare an input source.

## 13. Saving stdout and stderr to Properties to Inspect Content

Some tools return a small value over stdout, such as a version string. You can capture that content and inspect it:

```xml
<exec executable="tool"
      outputproperty="tool.version"
      errorproperty="tool.version.error"
      resultproperty="tool.version.exit"
      failonerror="false">
    <arg value="--version"/>
</exec>

<echo message="Tool version: ${tool.version}"/>
```

You can then check the exit code or use conditions on the property content if the goal is version verification. Remember that Ant properties are immutable; use distinct property names per run if multiple results need to be collected in the same project.

For multi-line stdout/stderr, large data, or long-term retention, files are usually better suited than properties.

## 14. Redirector and Output Across Multiple Invocations

When a target invokes the same program multiple times, decide whether logs should be written separately or appended.

### 14.1. Separate Log Files per Invocation

Example:

```xml
<exec executable="tool" output="build/logs/compile-step.out">
    <arg value="compile"/>
</exec>

<exec executable="tool" output="build/logs/package-step.out">
    <arg value="package"/>
</exec>
```

Each step gets its own log file, making it easy to identify which step produced which message.

### 14.2. Appending to the Same Log

```xml
<exec executable="tool" output="build/logs/tool.log" append="true">
    <arg value="compile"/>
</exec>

<exec executable="tool" output="build/logs/tool.log" append="true">
    <arg value="package"/>
</exec>
```

The log file contains output from both invocations. If you need to tell which part belongs to which step, add context via separate logs or a step that writes headers to the file.

### 14.3. Properties Are Not Cumulative Buffers

Do not reuse the same `outputproperty` as if it automatically concatenates stdout across multiple invocations. Ant properties are only set once; subsequent runs cannot update an existing value under standard property semantics.

If you need to concatenate results, write to a file with `append="true"`, or use another appropriate data-processing mechanism.

## 15. Timeouts and Non-Terminating Processes

The `timeout` attribute sets a maximum wait time for the process, in milliseconds.

Example with a 60-second limit:

```xml
<exec executable="integration-test"
      timeout="60000"
      failonerror="true"
      output="build/logs/integration-test.out"
      error="build/logs/integration-test.err">
    <arg value="--batch"/>
</exec>
```

If the process runs past the allowed time, Ant stops waiting according to the task's timeout mechanism and marks the operation as not completing normally. Check logs and task documentation to understand the exact status on your operating system.

Timeouts are useful when:

- Calling tools that may wait on the network or external services.
- Running integration tests at risk of hanging.
- Executing operations with strict time limits.
- Protecting CI from infinitely running jobs.

Do not set timeouts so short that valid tasks get terminated on slow CI machines. Choose values according to normal run times and pipeline requirements.

## 16. spawn and Limitations When Collecting Results

The `spawn="true"` attribute launches the process detached from Ant instead of waiting for the process to finish normally. This fits certain background processes that need to stay running after the target completes.

However, when using `spawn`, Ant cannot collect results under the normal synchronous model. Therefore, do not use `spawn` if you need to:

- Read the exit code after the process finishes.
- Wait for complete stdout/stderr.
- Decide whether the target continues or fails based on `resultproperty`.
- Use `timeout` as a synchronous command.

If the goal is checking a command, capturing logs, and handling exit codes, leave `spawn` at its default `false`.

## 17. Comprehensive Example: Running a Validator and Capturing All Three Results

Suppose a project has a `validator` program that needs to run on `src/main`. We want to:

- Save stdout to `validator.out`.
- Save stderr to `validator.err`.
- Save the exit code to a property.
- If the exit code is non-zero, fail the build with a message pointing to the logs.

Buildfile:

```xml
<property name="quality.log.dir" location="build/logs/quality"/>

<target name="prepare-validator-logs">
    <mkdir dir="${quality.log.dir}"/>
    <delete file="${quality.log.dir}/validator.out" quiet="true"/>
    <delete file="${quality.log.dir}/validator.err" quiet="true"/>
</target>

<target name="validate" depends="prepare-validator-logs">
    <exec executable="validator"
          dir="${basedir}"
          output="${quality.log.dir}/validator.out"
          error="${quality.log.dir}/validator.err"
          resultproperty="validator.exit.code"
          failifexecutionfails="true"
          failonerror="false">
        <arg value="--source"/>
        <arg value="src/main"/>
        <arg value="--format"/>
        <arg value="text"/>
    </exec>

    <condition property="validator.failed">
        <not>
            <equals arg1="${validator.exit.code}" arg2="0"/>
        </not>
    </condition>

    <fail if="validator.failed"
          message="Validation failed. See ${quality.log.dir}/validator.out and validator.err."/>
</target>
```

When running `ant validate`, Ant creates the log directory, deletes old logs, launches the validator, redirects both streams, and records the exit code. Then the buildfile inspects the exit code and stops the build if it is non-zero.

If the executable cannot be launched, `failifexecutionfails="true"` fails the task immediately. If the program runs but returns a non-zero code, `failonerror="false"` lets the target inspect `resultproperty` and then emit a message containing the log paths.

## 18. Comprehensive Example: Using redirector to Configure Input/Output

The example below uses a nested `redirector` to read input from a file, save stdout/stderr separately, and specify encodings:

```xml
<property name="processor.input" location="config/processor-input.txt"/>
<property name="processor.output" location="build/logs/processor.out"/>
<property name="processor.error" location="build/logs/processor.err"/>

<target name="run-processor">
    <mkdir dir="build/logs"/>

    <exec executable="processor"
          dir="${basedir}"
          resultproperty="processor.exit.code"
          failonerror="false">
        <arg value="--stdin"/>

        <redirector input="${processor.input}"
                    output="${processor.output}"
                    error="${processor.error}"
                    append="false"
                    inputEncoding="UTF-8"
                    outputEncoding="UTF-8"
                    errorEncoding="UTF-8"
                    logError="true"/>
    </exec>

    <echo message="Processor exit code: ${processor.exit.code}"/>
</target>
```

In the example, `redirector` manages stdin and both output streams; `resultproperty` remains an attribute of the `exec` task because the exit code is a process execution status, not text stream content.

## 19. Common Pitfalls When Redirecting Output

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Output file is empty | Program writes no stdout or writes results to stderr | Check both streams and tool documentation |
| Error file has content yet task succeeds | stderr does not determine exit code | Check `resultproperty` or enable `failonerror` |
| Program returns non-zero code yet build stays green | `failonerror` defaults to `false` and `resultproperty` is unchecked | Enable `failonerror="true"` or check `resultproperty` with `condition`/`fail` |
| Build fails immediately despite `failonerror=false` | Cannot launch executable; `failifexecutionfails` is still `true` | Check `executable`, `PATH`, permissions, and working directory |
| Output property is missing | Program produced no stdout, property was already set, or process did not run synchronously | Check logs, property name, and task invocation |
| Property retains value from an earlier run | Standard Ant properties are immutable | Use a new property name or write output to a separate file |
| Log gets overwritten | `append` not enabled | Use `append="true"` when appending is genuinely desired |
| Log contains data from old builds | File was not deleted before running | Delete log files or name files per build/run |
| Vietnamese characters corrupted | Output/error encoding does not match the program | Set encoding to the process's actual charset |
| No exit code to inspect | Process failed to launch, was detached via `spawn`, or task stopped before completion | Use synchronous `exec` and check launch/timeout errors |
| Pipeline or shell command behaves differently across OSes | Ant invokes executable directly, without shell syntax expansion | Use portable tasks or invoke a platform shell intentionally |
| Ant log does not show redirected stderr | `logError` not enabled or redirector configured only for file output | Enable `logError` if needed, or inspect the separate error file |

### 19.1. Do Not Use stderr to Decide Build Failure

A program may write warnings to stderr while still completing successfully. Example:

```text
Warning: using a deprecated option
```

If the process returns code `0`, it may still be considered successful under the program's contract. Conversely, a program might return code `1` while printing nothing to stderr. Therefore, use the exit code to decide success/failure; use stdout/stderr to inspect content and diagnose issues.

### 19.2. Do Not Use outputproperty for Very Large Logs

If a tool prints hundreds of thousands of lines, putting all of it into a property forces the build to keep large data in memory and makes observation difficult. Use `output`/`error` to write files, then use a separate log-processing tool if a small value needs to be extracted.

## 20. Workflow for Choosing a Collection Mechanism

You can choose based on the goal:

| Need | Recommended Mechanism |
|---|---|
| Save long stdout | `output="file"` |
| Save stderr separately | `error="file"` |
| Use short stdout in buildfile | `outputproperty="name"` |
| Use short stderr for diagnostics | `errorproperty="name"` |
| Check whether program succeeded or failed | `resultproperty="name"` or `failonerror="true"` |
| Allow specific exit codes yourself | `resultproperty` + `condition` + `fail` |
| Append logs across multiple runs | `append="true"` |
| Supply stdin from a file | `input="file"` |
| Supply stdin from a small string | `inputstring="..."` |
| Configure multiple redirection options | Nested `<redirector>` |
| Run synchronous process with time limit | `timeout` without `spawn` |

Before writing the buildfile, determine answers to three questions:

1. What data does the program produce on stdout and stderr?
2. Which exit codes are considered successful?
3. Does the result need to be stored in a file for operators to inspect, or in a property for the buildfile to process further?

Once those three questions are answered, choosing the Ant attributes becomes straightforward.

## 21. Principles for Maintainable Use of exec and redirector

- Separate `executable` and each argument with `<arg>`; avoid concatenating the entire command into a shell-dependent string.
- Set `dir` explicitly if the program needs to run in a specific directory.
- Distinguish stdout, stderr, and exit code.
- Use `output`/`error` for long logs and `outputproperty`/`errorproperty` for short content.
- Use `resultproperty` when custom decisions based on the exit code are needed.
- Enable `failonerror="true"` when every non-zero code must block the build.
- Keep `failifexecutionfails="true"` if the build cannot continue when the executable fails to launch.
- Do not use non-empty stderr as the sole criterion to conclude a process failed.
- Use `append` intentionally and delete old logs when clean results are needed.
- Set encodings according to the process's actual charset.
- Use `redirector` when structured input/output configuration or multiple options are needed.
- Avoid `spawn` when waiting for output and exit codes.
- Do not store secrets in properties and echo them to logs.
- Use reasonable timeouts for processes that might hang.

## 22. Conclusion

When Ant runs an external program, distinguish three results: stdout is standard output data, stderr is the error/diagnostic stream, and exit code is the process's termination status. Ant provides `output` and `error` to write the two streams to files; `outputproperty` and `errorproperty` to save content to properties; and `resultproperty` to save the exit code.

`failonerror` determines how non-zero exit codes are handled, whereas `failifexecutionfails` handles inability to launch the program. When multiple input/output options need to be controlled, nested `<redirector>` allows configuring files, properties, appending, and encodings in a dedicated element. Choosing the right mechanism for your data size and build goals keeps logs readable, ensures errors are caught accurately, and prevents CI pipelines from missing failure states.

## References

- [Apache Ant — Exec Task](https://ant.apache.org/manual/Tasks/exec.html)
- [Apache Ant — Redirector](https://ant.apache.org/manual/Types/redirector.html)
- [Apache Ant — Conditions](https://ant.apache.org/manual/Tasks/conditions.html)
- [Apache Ant — Fail Task](https://ant.apache.org/manual/Tasks/fail.html)
