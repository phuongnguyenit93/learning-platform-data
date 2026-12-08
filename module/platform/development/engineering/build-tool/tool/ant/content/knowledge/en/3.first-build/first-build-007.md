# Reading BUILD SUCCESSFUL, BUILD FAILED, and Exit Codes

When running an Ant command, the terminal prints many lines of information: the target currently running, tasks being executed, compiler messages, warnings, and finally the outcome of the entire build run. To tell whether the workflow succeeded or failed, developers need to read both the summary output Ant prints and the **exit code** the process returns to the operating system.

The two most prominent lines are `BUILD SUCCESSFUL` and `BUILD FAILED`. They indicate how Ant evaluated the build execution. The exit code adds a machine-readable signal: the standard convention is that `0` indicates success, while any non-zero value indicates an error. CI/CD systems rely on this signal to decide whether a build step should be considered successful.

## 1. What Sections Make Up Ant's Output?

When running a command such as:

```bash
ant clean jar
```

Ant reads the build file, determines the requested targets along with their dependent targets, executes the tasks, and prints summary information. A run can typically be read in three parts:

1. **Startup information:** which build file is being read, which project is running, and which targets were invoked.
2. **Execution information:** targets, tasks, compilation, copying, packaging messages, warnings, or errors.
3. **Final result:** `BUILD SUCCESSFUL` or `BUILD FAILED`, usually accompanied by total elapsed time.

Illustrative example of a successful build run:

```text
Buildfile: C:\projects\hello-ant\build.xml

clean:
   [delete] Deleting directory C:\projects\hello-ant\build

prepare:
    [mkdir] Created dir: C:\projects\hello-ant\build\classes

compile:
   [javac] Compiling 2 source files to C:\projects\hello-ant\build\classes

jar:
     [jar] Building jar: C:\projects\hello-ant\dist\hello-ant.jar

BUILD SUCCESSFUL
Total time: 1 second
```

Target names, log lines, paths, and timings in this example are illustrative. Real projects may have more targets and tasks, or different formatting depending on the Ant logger and configuration.

When reading logs, connect the execution details with the summary. A `[javac]` line shows that the compile task ran; a `[jar]` line shows that the packaging task ran. The `BUILD SUCCESSFUL` line indicates that Ant finished the build run without recording an unhandled build failure under the current configuration.

## 2. Meaning of BUILD SUCCESSFUL

`BUILD SUCCESSFUL` is the summary message indicating that Ant completed the requested execution without encountering an error that caused the build to be marked as failed.

For example:

```text
compile:
   [javac] Compiling 5 source files to build/classes

jar:
     [jar] Building jar: dist/application.jar

BUILD SUCCESSFUL
Total time: 2 seconds
```

In this example, Ant executed the `compile` target, then executed the `jar` target, and finished successfully. If the user's goal is to generate a JAR file, this is a good sign that the workflow reached the packaging step.

### 2.1. What Can Be Concluded?

When seeing `BUILD SUCCESSFUL`, you can conclude that:

- Ant completed the requested targets and the dependent targets it actually had to execute.
- Required tasks in the run did not cause Ant to record an unhandled build failure.
- The Ant process exited along the success path; normally the process returns exit code `0`.
- If the packaging target was invoked and ran successfully, the packaging task completed according to its configuration.

### 2.2. What Cannot Be Concluded Yet?

`BUILD SUCCESSFUL` alone does not prove that:

- The application behaves correctly according to business logic or has no runtime bugs.
- All tests ran. That is only true if the invoked target actually includes the necessary tests and test failures are not ignored.
- The JAR file is in the directory the user expects if output configuration differs from assumptions.
- All warnings have been addressed.
- The artifact will run on every machine or is compatible with every Java version.
- External tasks succeeded in a business sense if the task is configured to ignore errors.

For example, running only `ant compile` can cause Ant to print `BUILD SUCCESSFUL` even though the `test` and `jar` targets were never invoked. If an `exec` task is configured with `failonerror="false"`, an external command may return an error without the task failing the overall build. Therefore, check the actual targets and configuration before concluding the product has been thoroughly tested or released.

## 3. Meaning of BUILD FAILED

`BUILD FAILED` indicates that Ant recorded an error causing the build run to be marked as failed. Errors can occur while parsing the build file, preparing configuration, running a task, or evaluating a required condition.

Illustrative example:

```text
Buildfile: C:\projects\hello-ant\build.xml

compile:
   [javac] Compiling 3 source files to build/classes
   [javac] C:\projects\hello-ant\src\App.java:12: error: cannot find symbol
   [javac]         MissingService.run();
   [javac]         ^
   [javac]   symbol:   variable MissingService
   [javac]   location: class App

BUILD FAILED
C:\projects\hello-ant\build.xml:35: Compile failed; see the compiler error output for details.
Total time: 1 second
```

In this example, the first critical message is the compiler error stating it cannot find `MissingService`. The line `build.xml:35` indicates that the task or configuration causing the error is at line 35 of the build file. The `BUILD FAILED` line is the summary outcome of the entire run.

### 3.1. Reading Errors from the Nearest Root Cause

When a build fails, do not look only at the very last line. Read the log from top to bottom and identify the first specific error appearing in the relevant sequence of messages.

A useful reading order:

1. Find `BUILD FAILED` to confirm the build run failed.
2. Read immediately above it to find the error message from the task, compiler, or external program.
3. Look for the file path and line number if Ant points to a location in `build.xml`.
4. Cross-reference the active target with its dependent targets to know which stage produced the error.
5. Fix the root cause and re-run the exact target you need to verify.

A summary message like `Compile failed` is sometimes just a generic description. The specific cause may be in the preceding compiler output lines, such as a missing class, syntax error, type mismatch, or missing library.

### 3.2. Common Cause Categories

| Error Category | Example Symptoms | Investigation Direction |
|---|---|---|
| Build configuration | Cannot parse XML, invalid target or property | Check `build.xml`, target names, attributes, and XML elements |
| Environment | Cannot find Java, compiler, or external executable | Check `JAVA_HOME`, `PATH`, JDK, and tool paths |
| Source code | `cannot find symbol`, syntax or type errors | Read compiler output and fix the relevant source code |
| Dependencies/classpath | Package or class from library not found | Check JAR files, `path`, `fileset`, and task classpath |
| Files and directories | Input not found or output cannot be written | Check paths, permissions, and working directory |
| Testing | Test failed or assertion mismatch | Inspect test reports and identify the first failing test |
| External tools | Invoked command returns error or fails to start | Check executable, arguments, environment, and child process exit code |

Not all errors originate from Ant itself. Ant orchestrates tasks; errors may lie in the Java compiler, source code, libraries, external tools, or OS environment.

## 4. Distinguishing Warnings from Errors

In build logs, you may see words like `warning`, `error`, `failed`, or notices that some files are outdated. They do not mean the same thing.

- **Warning:** indicates something noteworthy, but the task can still continue. Warnings usually do not fail the build unless configuration treats warnings as errors.
- **Error:** indicates an operation could not complete as required. If the error is propagated to Ant as a build failure, the run finishes with `BUILD FAILED`.
- **Skipped:** a target or task may not run due to conditions, properties, or configuration logic. The build can still succeed if skipping is valid by design.
- **Up-to-date:** some tasks may not need to reprocess inputs because current outputs are considered valid. This is not an error.

For example, the compiler might emit warnings about deprecated APIs while still generating bytecode. Ant can still print `BUILD SUCCESSFUL`. If the project enables an option treating warnings as errors, the outcome may change. Read the specific compiler configuration and logs rather than relying only on the word `warning`.

## 5. What is an Exit Code?

An exit code is a numeric value that a process returns to the operating system upon termination. The calling shell or parent program can read this value to determine whether the command that just ran should be considered successful.

The standard convention for command-line programs is:

| Exit Code | Common Meaning |
|---:|---|
| `0` | Process terminated successfully |
| Non-`0` | Process terminated with an error or unsuccessful status |

For Ant, when a build run completes normally, the launcher typically returns `0`. When Ant marks a build as failed, the launcher returns a non-zero code so the shell and CI recognize the failure. The exact non-zero number may depend on the error type, launcher, or an external wrapper tool; in automation scripts, check for equal to `0` or not equal to `0`, rather than assuming every failure always produces the same number.

Example relationship between message and exit code:

```text
BUILD SUCCESSFUL  -> exit code 0
BUILD FAILED      -> non-zero exit code
```

This is the common interpretation when Ant finishes normally. If the process is interrupted by the user, the JVM crashes, the machine runs out of resources, or the shell cannot find the command, the output may lack these summary lines; in those cases, the exit code and shell messages still need to be examined.

### 5.1. Why Does CI/CD Need Exit Codes?

Humans can read logs and spot the `BUILD FAILED` line, but CI/CD systems need a machine-processable signal to decide the next step.

A pipeline can operate as follows:

```mermaid
flowchart TD
    A["CI invokes ant clean jar"] --> B["Ant executes targets"]
    B --> C{"Exit code = 0?"}
    C -->|"Yes"| D["Mark build step as successful"]
    D --> E["Allow next step according to pipeline"]
    C -->|"No"| F["Mark build step as failed"]
    F --> G["Stop or route to error handling per configuration"]
```

If `BUILD SUCCESSFUL` is printed to the screen but a wrapper script accidentally masks the exit code, CI may report the wrong status. Conversely, if the build fails yet the script still ends with a succeeding command, CI may mark the job green even though Ant returned an error.

Thus, logs and exit codes complement each other: logs help humans understand what happened; exit codes allow automated tools to determine the outcome.

## 6. Reading and Capturing Exit Codes in Each Shell

Each shell has a different way of reading the exit code of the command that just ran. Crucially, you must capture the code immediately after the Ant command, before running another command that could overwrite that state.

### 6.1. Linux and macOS (Bash/Zsh)

After running the command:

```bash
ant clean jar
```

Read the exit code immediately afterward with:

```bash
echo $?
```

Or store it in a variable:

```bash
ant clean jar
ant_status=$?
printf 'Ant exit code: %s\n' "$ant_status"

if [ "$ant_status" -eq 0 ]; then
    echo "Build completed successfully."
else
    echo "Build failed."
fi
```

`$?` holds the exit status of the most recently executed command. If you run `echo` or another command before saving it, `$?` will reflect the new command rather than Ant's result.

You can write this concisely using a conditional statement:

```bash
if ant clean jar; then
    echo "Build completed successfully."
else
    ant_status=$?
    echo "Build failed with exit code: $ant_status"
fi
```

In the `else` branch, `$?` is the failure code of the conditional command `ant clean jar`.

### 6.2. Windows PowerShell

In PowerShell, when calling a native program like `ant.bat`, use the `$LASTEXITCODE` variable to get the process exit code:

```powershell
ant clean jar
$antExitCode = $LASTEXITCODE

Write-Host "Ant exit code: $antExitCode"

if ($antExitCode -eq 0) {
    Write-Host "Build completed successfully."
} else {
    Write-Host "Build failed."
}
```

Do not confuse `$LASTEXITCODE` with `$?`. In PowerShell, `$?` is the Boolean success status of the most recent operation; `$LASTEXITCODE` stores the numeric exit code of the most recent native program. When passing Ant's status to another script or CI, the numeric code in `$LASTEXITCODE` is what you need.

If you want to save the log:

```powershell
ant clean jar > build.log 2>&1
$antExitCode = $LASTEXITCODE
Get-Content build.log
Write-Host "Ant exit code: $antExitCode"
```

Save `$LASTEXITCODE` immediately after the Ant command. Subsequent PowerShell operations should not be used in place of the Ant process exit code.

### 6.3. Windows Command Prompt (cmd.exe)

In Command Prompt, the `%ERRORLEVEL%` variable holds the exit code of the program that just ran:

```bat
ant clean jar
echo Ant exit code: %ERRORLEVEL%
```

If you need to save the value for further use:

```bat
ant clean jar
set "ANT_EXIT_CODE=%ERRORLEVEL%"
echo Ant exit code: %ANT_EXIT_CODE%

if not "%ANT_EXIT_CODE%"=="0" exit /b %ANT_EXIT_CODE%
```

In a `.bat` file, the snippet above assumes commands are on separate lines rather than expanding `%ERRORLEVEL%` inside an already-parsed parenthesized block. If you need to use variables inside a `(...)` block, understand delayed expansion and consider `!ERRORLEVEL!` after enabling `setlocal EnableDelayedExpansion`.

`exit /b` returns the exit code from the batch file to the calling program. This is important when a batch file is called by CI: if Ant fails, the script needs to return the failure status instead of continuing and exiting with code `0` from another command.

## 7. Being Careful When Redirecting Logs or Using Pipelines

When recording logs, preserve Ant's exit code. A simple approach is redirecting output directly to a file:

```bash
ant clean jar > build.log 2>&1
ant_status=$?
```

`2>&1` merges standard error into standard output so both are written to the file. Capturing the exit code right after the redirection command still obtains Ant's status.

If using a pipeline to both display and save logs:

```bash
ant clean jar 2>&1 | tee build.log
```

In Bash, without `pipefail` enabled, a pipeline's default exit code is typically the code of the last command (`tee`). When Ant fails but `tee` writes the file successfully, the pipeline can return `0`. You can use:

```bash
set -o pipefail
ant clean jar 2>&1 | tee build.log
pipeline_status=$?
```

`pipefail` makes the pipeline return a non-zero status if any command in the pipeline fails. If you need Ant's own exit code separately in Bash, save the `PIPESTATUS` array right after the pipeline:

```bash
ant clean jar 2>&1 | tee build.log
pipeline_statuses=("${PIPESTATUS[@]}")
ant_status=${pipeline_statuses[0]}
tee_status=${pipeline_statuses[1]}
printf 'Ant: %s, tee: %s\n' "$ant_status" "$tee_status"
```

This is a critical point in CI scripts: a pipeline can discard a build command's status if the author does not explicitly preserve the exit code.

## 8. Why Can BUILD FAILED Still Have Subsequent Logs?

In some cases, Ant can continue executing independent targets after one target fails if the user enables the `-keep-going` option:

```bash
ant -keep-going build-all
```

This option allows Ant to proceed with targets that do not depend on the failed target in order to gather more information about other errors. However, if a build error occurred, the overall result is still a failure. Seeing more log lines after an error does not mean the build recovered and succeeded.

In addition, a target may call an external program. For example, an `exec` task with `failonerror="false"` lets a child command return a non-zero code without necessarily making the task fail the Ant build. This can be used intentionally, but if misconfigured, the build may print `BUILD SUCCESSFUL` even though a secondary operation failed.

When verifying whether an external step truly succeeded, inspect how the task handles the child program's exit code rather than looking only at Ant's summary line.

## 9. Commonly Misread Situations

| Situation | Correct Interpretation |
|---|---|
| Warnings present, yet `BUILD SUCCESSFUL` | Warnings do not necessarily fail the build; check compiler configuration and project requirements |
| Error line in log followed by `BUILD FAILED` | Identify the root error above and the failing target/task |
| Task logs appear after an error | Ant may be using `-keep-going`, or a task handles errors according to its configuration |
| `BUILD SUCCESSFUL` yet no JAR file found | A non-packaging target may have run, output may be elsewhere, or a task is configured to ignore errors |
| Terminal shows `BUILD FAILED` yet CI stays green | Script may have overwritten or failed to propagate Ant's exit code |
| Neither `BUILD SUCCESSFUL` nor `BUILD FAILED` appears | Process may have been interrupted, JVM/shell crashed, or launcher failed to start; check exit code and shell messages |
| Ant returns non-`0` yet log is unclear | Capture full logs, re-run at an appropriate verbosity level, and check startup or external tool errors |

Do not write scripts that search for the string `BUILD SUCCESSFUL` in logs as a substitute for exit codes. The text is for human readers; the exit code is the primary signal shells and CI use to evaluate the process.

## 10. Increasing Detail When Investigating Failures

If default logs are insufficient to pinpoint an error, you can ask Ant to print more information:

```bash
# Print more detailed information about execution steps
ant -verbose clean jar

# Print deeper debug information
ant -debug clean jar

# Write Ant log to a specified file
ant -logfile build.log clean jar
```

`-verbose` and `-debug` help observe more of Ant's behavior. `-logfile` tells Ant to write logs to a file. Depending on the Ant version and logger, displayed content may vary; pick just enough verbosity to find the cause without making the log unreadable.

When sharing logs with others, check whether they contain personal paths, usernames, environment details, or sensitive parameters. Only send the portions necessary to explain the error.

## 11. Practical Workflow for Reading Build Results

When an Ant run completes, you can follow this order:

1. Identify the command and targets invoked, such as `ant clean jar`.
2. Locate the summary line `BUILD SUCCESSFUL` or `BUILD FAILED`.
3. Read the targets/tasks that ran to know the actual scope of work performed.
4. If failed, locate the specific error message near the failing task and determine the root cause.
5. Read the exit code immediately after the Ant command in the shell.
6. If the build succeeded, verify expected outputs exist in the right locations and run any necessary tests.
7. If running in CI, verify the script preserves failure exit codes and the pipeline reflects the true status.

For example, when aiming to produce a JAR:

```bash
ant clean jar
```

If the log ends with `BUILD SUCCESSFUL`, check for the JAR file in `dist` or at the path configured in the `jar` task's `destfile` attribute. If the result is `BUILD FAILED`, locate the first error from the compiler or packaging task, fix the cause, and re-run. If the exit code is `0` yet the file does not exist, inspect which targets actually ran and the output configuration; do not rely on the exit code alone to conclude the expected file was created.

## 12. Conclusion

`BUILD SUCCESSFUL` and `BUILD FAILED` are summary messages helping humans recognize the outcome of an Ant run. The exit code is the numeric signal shells and CI/CD systems use to automatically distinguish success from failure: `0` typically means success, while non-zero means unsuccessful.

When reading build results, combine three pieces of information: the targets/tasks that actually ran, error or warning logs, and the process exit code. This reading approach determines accurately what work Ant completed, where an error occurred, and whether automation systems are receiving the right result.
