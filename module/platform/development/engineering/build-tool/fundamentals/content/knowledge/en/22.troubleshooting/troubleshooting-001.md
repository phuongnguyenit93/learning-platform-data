# Reading Exit Codes, Root Error Messages, and Cause Chains

When a Gradle command finishes, the terminal or CI system receives the **exit code** (process exit code) of the Gradle process. This code indicates whether the build command succeeded or failed at the process level. It does not describe the failure details, such as whether it was caused by compilation, dependencies, testing, configuration, or the environment.

To find the cause, you need to read multiple layers of information together: the exit code, the line where Gradle reports the failed task, the **What went wrong** section, the error location, and the exception chain including **Caused by** or **Suppressed**. A message like **Execution failed for task** usually only identifies which task failed; the specific cause may lie deeper in compiler output, connection errors, configuration errors, or the underlying exception.

This lesson explains how to read those signals in order, how to gather more information using Gradle options, and how to turn the findings into reproducible investigation steps on a development machine or CI.

## 1. What Is an Exit Code?

An exit code is an integer that a process returns to the operating system when it terminates. The shell or CI system uses this code to decide the next step.

Common convention:

- **0**: the process completed successfully.
- **Non-zero**: the process reported an error or did not complete as requested.

With Gradle, a successful build usually returns code 0. When a build fails, Gradle returns a non-zero code, typically 1. You should not rely on a specific numeric code to distinguish all types of Gradle errors; there is no fixed exit code table such as "code 2 means dependency error, code 3 means compile error" for all cases.

Example:

~~~text
BUILD SUCCESSFUL in 4s
5 actionable tasks: 5 executed
Process finished with exit code 0
~~~

And when the build fails:

~~~text
BUILD FAILED in 2s
3 actionable tasks: 2 executed, 1 failed
Process finished with exit code 1
~~~

The **Process finished with exit code** line may be displayed by the IDE, terminal, or runner. Meanwhile, **BUILD SUCCESSFUL** or **BUILD FAILED** is the result message printed by Gradle.

The exit code is a high-level signal for the shell/CI. To know where the failure occurred, you need to read the logs and exceptions.

## 2. Gradle Exit Codes Are Different from Task Outcomes

A build consists of many tasks. Each task can have an outcome such as:

| Task outcome | Meaning |
|---|---|
| **SUCCESS** or no special suffix | The task action ran and completed |
| **UP-TO-DATE** | Existing outputs are valid; no need to run the action |
| **FROM-CACHE** | Outputs were restored from the build cache |
| **NO-SOURCE** | The task was selected, but there are no matching sources |
| **SKIPPED** | The task was selected, but its action was skipped based on a condition |
| **FAILED** | Task execution failed |

These outcomes are not process exit codes. A task can be UP-TO-DATE while the overall build succeeds with code 0. A task can be SKIPPED and the build still succeeds. If a required task fails and the error is not handled, Gradle typically ends the build with a non-zero code.

Additionally, a build can fail before any task runs—for example, if the settings script or build script fails to compile, a plugin cannot be found, or dependencies cannot be resolved during the configuration phase.

Therefore, do not infer the error type solely from the exit code or from the number of executed tasks.

## 3. How Do the Shell and CI Capture the Exit Code?

The exit code must be read immediately after running the Gradle command. If you run another command first, the shell's status variable may have already changed.

### Bash or similar shells

~~~bash
./gradlew build
status=$?

if [ "$status" -eq 0 ]; then
    echo "Build succeeded"
else
    echo "Build failed with exit code $status"
fi
~~~

In Bash, the **$?** variable holds the exit code of the most recent command. Assign it immediately after the Gradle command.

If piping output:

~~~bash
set -o pipefail
./gradlew build 2>&1 | tee build.log
status=$?
~~~

**pipefail** makes a pipeline return the error of a command inside the pipe rather than reflecting only the status of the last command. Without pipefail enabled, using tee can cause a script to mistakenly treat the pipeline as successful even when Gradle failed.

### PowerShell on Windows

~~~powershell
.\gradlew.bat build
$gradleExitCode = $LASTEXITCODE

if ($gradleExitCode -eq 0) {
    Write-Host "Build succeeded"
}
else {
    Write-Host "Build failed with exit code $gradleExitCode"
}
~~~

For native programs like gradlew.bat, **$LASTEXITCODE** holds the process exit code. The **$?** variable only indicates the success/failure status of the last PowerShell command and does not replace the numeric exit code.

### Command Prompt on Windows

~~~bat
call gradlew.bat build
echo %ERRORLEVEL%
~~~

**%ERRORLEVEL%** holds the exit code of the command just executed. From a batch script, you can use this value to decide whether to proceed with packaging or release steps.

### In CI

Most CI runners treat a non-zero process exit code as a failed step. Therefore, you should not catch an error and return 0 if the build actually failed, unless the pipeline intentionally handles the failure and records the result separately.

For example, a script that runs Gradle and continues to upload artifacts despite a build failure can make the pipeline falsely report green or release stale artifacts. Preserve Gradle's original exit code for mandatory check steps.

## 4. Reading Gradle's Final Output Section

A failure log typically looks like this:

~~~text
> Task :app:compileJava FAILED

FAILURE: Build failed with an exception.

* What went wrong:
Execution failed for task ':app:compileJava'.
> Compilation failed; see the compiler output below.

* Try:
> Run with --stacktrace option to get the stack trace.
> Run with --info or --debug option to get more log output.
> Run with --scan to get full insights.

BUILD FAILED in 3s
~~~

Read in order:

1. **Task path**: which task failed, e.g., **:app:compileJava**.
2. **What went wrong**: Gradle's direct description of the error.
3. **Detailed messages below**: the compiler, plugin, or library may provide the specific error.
4. **Try**: suggested options to get more information.
5. **BUILD FAILED**: the overall result of the build.

The **Execution failed for task** line is important information, but it is usually a Gradle wrapper layer. It is not necessarily the ultimate root cause. For compilation errors, useful details may appear in compiler diagnostic lines before the summary. For runtime or plugin errors, the cause may lie inside the stack trace.

## 5. Distinguishing General Messages from the Root Error

Example:

~~~text
Execution failed for task ':app:runIntegrationTest'.
> There were failing tests. See the report at: ...

OrderRepositoryIntegrationTest > connectsToDatabase FAILED
    java.net.ConnectException: Connection refused
~~~

The general message is that the integration test task failed because tests did not pass. The cause may be that the test could not connect to the database.

If you only focus on the **Execution failed for task** line, you know which task failed, but you do not yet know what to fix. Look for the nearest actionable diagnostic:

- Which test failed?
- Which host and port is the test connecting to?
- Is the database running?
- Are the credentials, network, or container correct?
- Did the error appear before or after the test sent the request?

Another example:

~~~text
Execution failed for task ':app:compileJava'.
> Compilation failed

/path/to/Main.java:18: error: cannot find symbol
    Customer customer = new Customer();
    ^
  symbol:   class Customer
  location: class Main
~~~

Here, the compiler diagnostic provides the specific information: the Customer type cannot be found at line 18. It could be a missing import, the source file not being in the source set, an undeclared project dependency, or the class not being on the compile classpath.

The principle is to find the first message indicating the technical condition that was violated, then trace the information leading to it.

## 6. Exception Chains and the Meaning of Caused by

A Java exception can wrap another exception. The outer exception describes the context in which a handling layer detected the failure; the inner exception indicates the cause thrown at a lower layer.

Example:

~~~text
org.gradle.api.tasks.TaskExecutionException:
Execution failed for task ':app:run'.

Caused by: org.gradle.process.internal.ExecException:
Process 'command ...' finished with non-zero exit value 1

Caused by: java.net.ConnectException:
Connection refused
~~~

You can read the chain as follows:

- **TaskExecutionException**: Gradle reports that the task failed.
- **ExecException**: the task ran a child process and that process returned a non-zero exit code.
- **ConnectException**: the child program could not connect to the target service.

In this example, the connection error is the deepest displayed cause. However, the last Caused by line is not always the only thing that needs fixing. You need to read both the context of the wrapping layers and the information in the task or plugin.

### What is the root cause?

The root cause is the underlying reason explaining why the chain of operations failed. In an exception chain, it often appears in the deepest cause, though there are cases where the original exception is not preserved or the error is represented by a separate diagnostic rather than an exception.

Examples:

- Compiler reports missing symbol: the root error is that the type or member cannot be resolved.
- HTTP request returns 401: the root error may be credentials or access permissions.
- Database connection refused: the service is not listening at the address/port or the connection is being rejected.
- NoSuchMethodError: the runtime is loading a class version that lacks a method required by the bytecode.
- Could not find plugin: the plugin ID, version, repository, or plugin management configuration does not match.

Do not try to fix upper-layer exception wrappers when the real cause lies in configuration or dependencies underneath.

## 7. How Does Caused by Differ from Suppressed?

A Java Throwable can contain:

- **Cause**: the exception that caused the current exception.
- **Suppressed exceptions**: exceptions thrown while handling or cleaning up another error.

Example:

~~~java
try {
    useResource();
} catch (Exception primary) {
    throw new IllegalStateException("Operation failed", primary);
}
~~~

The original exception is attached as the cause of IllegalStateException.

With try-with-resources, if the try block body throws an exception and closing the resource also fails, the exception during close can be attached to the suppressed list so it does not mask the primary error.

When reading a stack trace:

- **Caused by** usually helps trace down to the cause of the current exception.
- **Suppressed** is usually a secondary error occurring during handling or cleanup.
- Do not ignore suppressed exceptions if they indicate that resources were not closed or cleanup failed.
- Do not treat the first suppressed exception as the root cause when the primary exception already points out the initial error.

Example:

~~~text
java.lang.IllegalStateException: Request failed
    at com.example.Client.send(Client.java:42)
    Suppressed: java.io.IOException: Failed to close response
        at com.example.Client.close(Client.java:67)
Caused by: java.net.SocketTimeoutException: Read timed out
    at ...
~~~

In this example, the timeout is the cause of the request failure; the close error is an additional issue to investigate separately.

## 8. Using Stack Traces to Locate Where the Error Originated

A stack trace is a list of frames showing the call path at the moment the exception was thrown.

Example:

~~~text
Caused by: java.lang.IllegalArgumentException: Invalid customer id
    at com.example.CustomerService.load(CustomerService.java:54)
    at com.example.OrderService.create(OrderService.java:81)
    at com.example.app.Main.main(Main.java:22)
~~~

Read from top to bottom within the same stack trace:

- The first line of the exception gives the error type and message.
- The frames near the top are usually where the exception was thrown or detected.
- The frames below show the call path leading to that location.
- Frames belonging to the JDK or framework may show that the error occurred inside a library, while the invalid data may have originated from the application caller.

Look for files and line numbers belonging to your project's source first. Open the exact line and inspect input values, object state, and preconditions before the library call.

Stack traces do not always contain application source lines. An error may occur inside native code, the compiler, the daemon, a worker process, or a packaged library without source lines.

## 9. Phases Where Errors Can Occur in Gradle

Not all errors are task execution failures. They can be categorized by phase:

| Phase | Common symptoms | Investigation direction |
|---|---|---|
| Wrapper/JVM startup | Java not found, failed to download Gradle distribution, JVM fails to start | JAVA_HOME, PATH, wrapper properties, network |
| Settings evaluation | Error in settings.gradle(.kts), incorrect project include | Settings file and project paths |
| Plugin resolution | Plugin not found or failed to download | Plugin ID/version, pluginManagement, and repositories |
| Build script compilation/evaluation | Syntax or API error in build.gradle(.kts) | Indicated file line, plugin DSL, and versions |
| Dependency resolution | Could not resolve, Could not find, HTTP/SSL error | Coordinates, repositories, credentials, metadata, network |
| Task execution | Task path FAILED, Execution failed for task | Task action, inputs/outputs, stack trace |
| Test execution | Test class/method FAILED, assertion or exception | Test report, test logs, and fixtures |
| Packaging/runtime | Artifact builds successfully but fails to run | Manifest, classpath, resources, dependencies, and runtime |

Identifying the right phase helps you choose which commands and files to inspect. If settings evaluation fails, running dependencyInsight on a configuration will not help because the project has not finished configuring yet.

## 10. Identifying Dependency Resolution Errors

A dependency error typically looks like this:

~~~text
Could not resolve all files for configuration ':app:runtimeClasspath'.
> Could not find com.example:client:2.0.0.
  Searched in the following locations:
    ...
~~~

Or:

~~~text
Could not GET 'https://repo.example.com/...'.
> Received status code 401 from server
~~~

Distinguish the causes:

- **Could not find**: the coordinates or version do not exist in the searched repositories, or the repository does not provide the corresponding metadata.
- **401 Unauthorized**: credentials are missing or invalid.
- **403 Forbidden**: the account is recognized but lacks access permissions.
- **404 Not Found**: the URL/artifact does not exist, or the repository returns 404 for unauthorized resources.
- **PKIX path building failed**: the JVM does not trust the server's certificate chain.
- **Connection timed out**: no response was received within the timeout period.
- **Connection refused**: the connection was rejected at the target host/port.
- **No matching variant**: the module has variants, but the consumer's attributes are incompatible with the published variants.

The lines below the Gradle message usually indicate the relevant URL, repository, configuration, or variant. Do not change the version immediately if the error is actually authentication or network related.

## 11. Identifying Compilation Errors and Test Failures

### Compilation errors

Compiler diagnostics usually include the file, line, column, and description:

~~~text
Main.java:18: error: cannot find symbol
Main.java:24: error: incompatible types
Main.java:31: error: method ... cannot be applied to given types
~~~

This is more specific information than the compileJava task's exception wrapper. Check imports, data types, method signatures, source sets, module readability, and the compile classpath.

### Test failures

When the test task fails, Gradle may print:

~~~text
> Task :test FAILED

Some tests failed. See the report at:
file:///.../build/reports/tests/test/index.html
~~~

Open the report to identify the class, method, assertion, and exception. Distinguish:

- Assertion failure: actual result differs from expected.
- Exception in test: application code or fixture threw an exception.
- Test infrastructure failure: database, port, container, or service is not ready.
- Test discovery failure: the test framework could not find or launch tests according to configuration.

A failed test task does not mean every test failed. The report shows the counts of passed, failed, and skipped tests.

## 12. Gradle Options for Gathering More Information

You can increase the level of detail step by step, avoiding turning on overly verbose logs right from the start.

| Option | Effect |
|---|---|
| **--stacktrace** | Prints the stack trace for exceptions |
| **--full-stacktrace** | Prints a fuller stack trace, including internal frames |
| **--info** | Prints additional information about the build process and tasks |
| **--debug** | Very detailed logging, useful for deep investigation |
| **--console=plain** | Uses plain text output, suitable for saving CI logs |
| **--warning-mode all** | Displays all deprecation warnings |
| **--continue** | Continues running independent tasks after a task fails if the graph allows |
| **--scan** | Generates a Build Scan to view detailed build insights on the configured service |

Example starting with stack trace:

~~~bash
./gradlew build --stacktrace --console=plain
~~~

If more information is needed:

~~~bash
./gradlew build --info --stacktrace --console=plain
~~~

When deep investigation is needed:

~~~bash
./gradlew build --debug --stacktrace --console=plain
~~~

Debug logs may contain internal paths, repository details, headers, or sensitive data depending on plugins and the environment. Do not post raw debug logs in public places without reviewing and removing secrets.

A Build Scan may send build information to a scan service. Use it only in accordance with your organization's policy, especially for private repositories, internal project names, environment details, and sensitive data.

## 13. How Does --continue Help When There Are Multiple Errors?

By default, when a task fails, Gradle may stop tasks that depend on it. Independent tasks may not be run if the build stops early.

The option:

~~~bash
./gradlew build --continue
~~~

allows Gradle to continue running tasks that do not depend on the failed task, within what the task graph and remaining conditions allow. Ultimately, the build will still report failure if any task failed.

This is useful when you want to collect multiple independent errors in a single run, such as multiple subprojects with their own tests.

Do not use --continue to hide errors or treat the build as successful. It changes how Gradle continues executing after a failure; it does not turn a FAILED task into a successful task.

## 14. Reading Errors in Multi-Project Builds

In a multi-project build, the full task path helps identify the project causing the error.

Example:

~~~text
> Task :services:api:compileJava FAILED
> Task :libraries:domain:test
~~~

Task **:services:api:compileJava** belongs to project services:api. The leading colon represents the root, and subsequent segments represent the project path and task.

When investigating:

1. Record the full task path.
2. Run that task individually using its project path.
3. Inspect the dependencies of the relevant configuration in that project.
4. Check which project dependency provides the missing class or artifact.
5. Determine whether the error originates in the producer or the consumer.

Example:

~~~bash
./gradlew :services:api:compileJava --stacktrace --info
~~~

Inspect the project's dependencies:

~~~bash
./gradlew :services:api:dependencies --configuration compileClasspath
~~~

Trace a specific dependency:

~~~bash
./gradlew :services:api:dependencyInsight --dependency domain --configuration compileClasspath
~~~

A consumer project may report an error due to an unsuitable output from a producer project. You need to identify both the project creating the class/artifact and the project using it, rather than only editing the build script of the task reporting FAILED.

## 15. Distinguishing Deprecation Warnings from Build Failures

Gradle may display warnings such as:

~~~text
Deprecated Gradle features were used in this build,
making it incompatible with a future Gradle version.
~~~

This warning indicates that the build is using deprecated APIs or behaviors. It does not necessarily cause the current build to fail.

You can view all warnings:

~~~bash
./gradlew build --warning-mode all
~~~

Distinguish between:

- **Warning**: an alert about behavior or APIs that should be addressed.
- **Error**: an issue that prevents a configuration step or task from completing.
- **Build failure**: the overall result when an unhandled error occurs.

A warning can become an error after upgrading Gradle if the API is removed. Therefore, deprecations should be addressed before major version upgrades, but warnings should not be mistaken for the cause of a current task FAILED.

## 16. Reading Daemon Logs and Environment Errors

The Gradle daemon runs in the background and keeps its own logs in the Gradle User Home, usually under the directory:

~~~text
.gradle/daemon/<gradle-version>/
~~~

Log filenames may contain the process ID. Daemon logs are useful when errors involve the JVM, daemon crashes, workers, or communication with the daemon.

Some checks to perform:

- Verify the JDK being used with `java -version`.
- Check JAVA_HOME and the Gradle toolchain.
- Run again with --no-daemon to compare if the daemon is suspected.
- Check the daemon log when the terminal only shows a communication error.
- Verify read/write permissions for the project directory and Gradle User Home.
- Check memory, disk space, and whether the OS terminated the process.

Command to inspect daemons:

~~~bash
./gradlew --status
~~~

Stop running daemons:

~~~bash
./gradlew --stop
~~~

Do not delete the entire Gradle cache as a first step. First, collect logs and determine whether there are signs of cache corruption.

## 17. Step-by-Step Error Reading Workflow

When a build fails, you can follow this workflow:

**Step 1: Record the command and exit code**

Save the full command, working directory, Gradle/JDK versions, and exit code. This helps reproduce the exact context.

**Step 2: Identify which phase the build failed in**

Determine whether the error occurred during wrapper startup, settings, plugin resolution, build script evaluation, dependency resolution, or task execution.

**Step 3: Find the task path if present**

Record the task with the FAILED suffix, such as **:app:compileJava** or **:service:test**. If there is no task path, the error may have occurred before the execution phase.

**Step 4: Read What went wrong**

Find Gradle's direct description. Identify whether this is a compiler, test, dependency, plugin, filesystem, or child process error.

**Step 5: Trace the exception chain**

Read each Caused by. Find the most specific exception or diagnostic that explains the error. Check suppressed exceptions as well if they indicate cleanup or secondary resources also failed.

**Step 6: Open the exact file and line**

If there is a source or build script path, open the exact line and inspect the input, configuration, or call causing the failure.

**Step 7: Run the smallest task that reproduces the error**

Example:

~~~bash
./gradlew :app:compileJava --stacktrace --info
~~~

Running a smaller task keeps the log short and eliminates unrelated tasks.

**Step 8: Change one cause at a time**

For example, fix repository credentials, dependency version, or source code separately. If you change multiple factors at once, it is hard to know which change actually solved the error.

**Step 9: Re-run and compare**

Check the exit code, task outcome, and new messages. Resolving one error may expose the next one; keep following the chain until the build completes.

**Step 10: Verify in a CI-equivalent environment**

If the error occurred on CI, check the same JDK, environment variables, credential scope, working directory, and Gradle command. A successful build on a local machine does not prove CI is fixed.

## 18. Example of Reading a Complete Cause Chain

Suppose CI reports:

~~~text
> Task :app:integrationTest FAILED

FAILURE: Build failed with an exception.

* What went wrong:
Execution failed for task ':app:integrationTest'.
> There were failing tests. See the report at:
  file:///workspace/app/build/reports/tests/integrationTest/index.html

* Try:
> Run with --stacktrace option to get the stack trace.

BUILD FAILED in 42s
Process finished with exit code 1
~~~

Initially, we know:

- The Gradle process failed and returned a non-zero exit code.
- The task path is **:app:integrationTest**.
- Gradle reports there are failing tests.
- The HTML report contains the test names and specific exceptions.

Opening the report, suppose we see:

~~~text
OrderRepositoryIntegrationTest > savesOrder FAILED

org.springframework.jdbc.CannotGetJdbcConnectionException:
Failed to obtain JDBC Connection

Caused by: org.postgresql.util.PSQLException:
Connection to localhost:5432 refused
~~~

Cause chain:

1. Task integrationTest failed because a test did not pass.
2. The test could not obtain a JDBC connection.
3. The PostgreSQL driver reported that the connection to localhost:5432 was refused.
4. You need to check whether the test database is running, port mapping is correct, service readiness is ensured, and connection string configuration in CI is accurate.

Increasing the stack trace can help see deeper call paths, but the report and connection message already provide an actionable cause. There is no need to modify repository logic if the database is not ready.

## 19. Example of an Error with Non-Zero Exit Code but No FAILED Task

Suppose a build script has a syntax error:

~~~text
Could not compile build file 'build.gradle.kts'.
> ... Unexpected tokens ...
~~~

In this case:

- The Gradle process returns a non-zero exit code.
- The build fails.
- There is not necessarily any task showing FAILED because the task graph may not have been created yet.
- You need to fix the build script at the location indicated by the compiler.

Another example is a plugin not found in the plugin repository. This is a plugin resolution error occurring during configuration. Running the test or compileJava task separately will not solve it because Gradle has not finished configuring the project.

This shows that a non-zero exit code only indicates that the command failed. Having no FAILED task does not mean the shell misreported; the error may have occurred before tasks began.

## 20. Keeping Useful Logs for CI

A good CI log should preserve:

- The exact Gradle command.
- Gradle Wrapper version and JDK version.
- Process exit code.
- Task path or failed phase.
- The What went wrong section.
- Appropriate stack traces.
- Test reports or dependency reports if relevant.
- Necessary environment details without containing secrets.

You can use:

~~~bash
./gradlew build --stacktrace --console=plain
~~~

If more detailed logs are needed:

~~~bash
./gradlew build --info --stacktrace --console=plain
~~~

Do not enable --debug for every CI build because logs become huge and may contain sensitive data. Use it only during targeted investigations, review logs before sharing, and store them according to your organization's security policy.

If using Build Scan, verify what data is uploaded and who has access. Scans are very useful for inspecting timelines, tasks, and dependencies, but internal information should not be uploaded in violation of project policy.

## 21. Common Pitfalls When Reading Exit Codes and Exceptions

| Misconception or symptom | Reality | How to handle |
|---|---|---|
| Exit code 1 means compilation error | Exit codes do not classify error types | Read the task path, What went wrong, and diagnostics |
| Execution failed for task is the root cause | It is usually a Gradle exception wrapper | Find the specific compiler output or Caused by |
| No FAILED task means the build succeeded | Errors can occur during settings or configuration | Identify the failed build phase |
| The last Caused by is always the only thing to fix | The deepest cause may just be a low-level symptom | Read the entire chain and task context |
| Suppressed exception is the primary cause | Usually a secondary error during cleanup | Identify the primary exception and inspect suppressed separately |
| UP-TO-DATE means the task failed | It means outputs are still valid | Read task outcomes accurately |
| --continue makes the build succeed despite errors | The build still fails if any task fails | Use it to collect additional independent errors |
| Deprecation warnings cause all build failures | Warnings may not fail the current build | Look for specific ERROR messages or FAILED tasks |
| Piping through tee always preserves Gradle's exit code | The shell may return the code of the last command in the pipe | Use pipefail or save the exit code properly |
| Deleting cache is the first step to fix errors | Can lose diagnostic data and fail to fix the cause | Collect logs and verify cache involvement first |

## 22. Key Principles to Remember

- Exit code 0 usually indicates the Gradle process succeeded; a non-zero code reports that the build or startup failed.
- Exit codes do not indicate the specific error type and are not individual task status codes.
- **Execution failed for task** identifies the failed task, but the cause may lie deeper.
- Read **What went wrong**, task path, compiler/test diagnostics, and the exception chain.
- **Caused by** represents the wrapped cause; **Suppressed** represents attached secondary errors.
- The root cause often lies deep in the chain, but you must read the context rather than just taking the last line.
- Errors can occur before task execution in the wrapper, settings, plugin resolution, build script, or dependency resolution.
- Use **--stacktrace**, **--info**, and **--console=plain** to get targeted information; enable **--debug** only when needed and protect logs.
- Use **--continue** to run additional independent tasks after a failure, not to turn a failed build into a success.
- In multi-project builds, record the full task path to identify the right project.
- Read the exit code immediately after the Gradle command; pay attention to how Bash, PowerShell, Command Prompt, and CI propagate status.
- Reproduce the error with the smallest task, change one cause at a time, and re-verify in a CI-equivalent environment.

The exit code indicates the result of the Gradle process at the OS level. Task messages and the exception chain tell you where and why the error occurred. By reading in the right order from overall outcome to specific diagnostics, developers can pinpoint the real cause, fix the right configuration or source code layer, and ensure CI accurately reflects the build status.
