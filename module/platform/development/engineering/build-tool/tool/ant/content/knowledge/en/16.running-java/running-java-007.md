# Managing Timeout, Exit Codes, and `failonerror`

When using Apache Ant's `<java>` task to run a Java program, the build needs to know whether the program has finished, how long it took, and whether that outcome counts as a success. If the application hangs, runs too long, or returns an error code, Ant must handle it appropriately so the pipeline does not continue as if everything succeeded.

Three important attributes of the `<java>` task are:

- `timeout`: limits the execution duration of the forked Java process.
- `resultproperty`: stores the process's exit code in an Ant property.
- `failonerror`: instructs Ant to fail the build when the program returns a non-zero code.

These attributes are typically used alongside `fork="true"`, because when forked, the program runs in a separate OS process and Ant can manage its runtime duration as well as its exit code.

## 1. Understanding the Java Process Launched by Ant

The `<java>` task can run a Java class inside Ant's JVM or create a separate JVM:

~~~xml
<target name="run-application">
    <java classname="com.example.Main">
        <classpath>
            <pathelement location="build/classes" />
        </classpath>
    </java>
</target>
~~~

By default, `fork` is `false`. In that mode, the Java class runs inside the JVM executing Ant. It is not a separate operating-system process from which Ant collects an exit code like a child program. The executed class can share JVM state with Ant, such as system properties, static state, threads, and loaded resources.

If you need to limit execution time, read the program's exit code, or isolate the application from Ant's JVM, enable fork:

~~~xml
<target name="run-application">
    <java classname="com.example.Main"
          fork="true">
        <classpath>
            <pathelement location="build/classes" />
        </classpath>
    </java>
</target>
~~~

When `fork="true"`, Ant launches a child JVM to run the specified class. Ant can wait for this process to exit, inspect the exit code, and enforce a timeout.

| Mode | How It Runs | Process Control Capability |
|---|---|---|
| `fork="false"` | Runs class in Ant's JVM | No exit code from an independent child process; process timeout does not apply |
| `fork="true"` | Launches a separate JVM | Can manage timeout, result property, and exit-code failure handling |
| `fork="true" spawn="true"` | Launches a detached process | Ant does not wait for completion and cannot collect the exit code |

If a step is a mandatory prerequisite for the build to succeed, you should normally not use `spawn`, because Ant cannot wait and confirm that the work finished.

## 2. Limiting Runtime with `timeout`

### 2.1. Meaning of `timeout`

The `timeout` attribute sets a time limit for the forked Java process. The unit is milliseconds, not seconds.

For example, to limit an application to running at most 60 seconds:

~~~xml
<target name="run-with-timeout">
    <java classname="com.example.Main"
          fork="true"
          timeout="60000"
          failonerror="true">
        <classpath>
            <pathelement location="build/classes" />
        </classpath>
    </java>
</target>
~~~

In this example:

- `fork="true"` creates a separate JVM.
- `timeout="60000"` sets a limit of 60,000 milliseconds, equivalent to 60 seconds.
- `failonerror="true"` tells the build to fail if the program exits with a non-zero code.

When the time expires and the process has not exited, Ant terminates the managed process and reports a timeout error. This differs from the application terminating on its own and returning a normal error code.

### 2.2. Choosing an Appropriate Duration

Do not set the timeout too short just to make the pipeline fail fast. An application may need different amounts of time depending on data, machine load, network conditions, or the CI runner.

You can use a property to manage the limit:

~~~xml
<property name="app.timeout.ms" value="120000" />

<target name="run-application">
    <java classname="com.example.Main"
          fork="true"
          timeout="${app.timeout.ms}"
          failonerror="true">
        <classpath>
            <pathelement location="build/classes" />
        </classpath>
    </java>
</target>
~~~

The caller can override the limit for a specific environment:

~~~text
ant -Dapp.timeout.ms=300000 run-application
~~~

This example sets the timeout to 300,000 milliseconds, equivalent to 5 minutes. Keep property naming and units consistent in the project; the `.ms` suffix helps readers recognize that the value is in milliseconds.

### 2.3. Timeout Is Not a Wait Time Between Tasks

The `<java>` task's timeout limits the forked Java process. It does not set an overall deadline for the entire target or the entire build. If a target runs multiple tasks, each task has its own duration; total build time can exceed the timeout of a single Java invocation.

If you need to limit the total duration of the entire pipeline, configure a timeout in the CI system or external orchestrator. CI timeouts and Java task timeouts address two different scopes:

- The Java task timeout limits a single application execution.
- The CI timeout limits an entire job or pipeline step according to runner policy.

### 2.4. Limitations to Keep in Mind

Timeout only takes effect when Java is forked. With `fork="false"`, the class runs inside Ant's JVM, so Ant cannot terminate a separate child process after a duration.

If the application spawns additional child processes, terminating the main JVM does not necessarily guarantee that all child processes are terminated across all operating systems. If the program invokes external tools or creates a process tree, process-tree management is needed in the application or execution environment.

When a timeout occurs, treat it as an execution failure requiring investigation. Do not assume the application completed cleanup, flushed data, or closed resources as it would during normal termination.

## 3. Capturing the Exit Code with `resultproperty`

### 3.1. What Is an Exit Code?

An operating-system process typically terminates with a numeric code. By common convention:

- `0`: the program completed successfully.
- Non-zero: the program reported an error or special status.

The exact meaning of each non-zero code is defined by the application itself. Ant captures the exit code of the forked Java process and can store that value in a property.

Example:

~~~xml
<target name="run-worker">
    <java classname="com.example.Worker"
          fork="true"
          failonerror="false"
          resultproperty="worker.exit.code">
        <classpath>
            <pathelement location="build/classes" />
        </classpath>
    </java>

    <echo message="Worker exit code: ${worker.exit.code}" />
</target>
~~~

The `resultproperty` attribute is only meaningful when `fork="true"`. Without forking, the class runs in Ant's JVM and there is no child-process exit code in this sense.

In the example, `failonerror="false"` allows the target to continue after the program returns a non-zero code so the build can read and handle the result. This is also the default for the Java task, but it is good practice to write it explicitly when subsequent logic actively checks the exit code.

### 3.2. Using the Result Code to Decide the Next Step

You can check the exit code using the `<condition>` task after the Java task finishes:

~~~xml
<target name="run-and-check">
    <java classname="com.example.Worker"
          fork="true"
          failonerror="false"
          resultproperty="worker.exit.code">
        <classpath>
            <pathelement location="build/classes" />
        </classpath>
    </java>

    <condition property="worker.succeeded">
        <equals arg1="${worker.exit.code}" arg2="0" />
    </condition>

    <fail unless="worker.succeeded"
          message="Worker failed with exit code ${worker.exit.code}" />
</target>
~~~

Execution order is critical:

1. Ant launches `Worker` and waits for the process to exit.
2. The exit code is written to `worker.exit.code`.
3. The `condition` task compares that code against `0`.
4. If the code is non-zero, the `worker.succeeded` property is not set.
5. The `fail` task stops the build with a message containing the result code.

Placing `condition` inside the target after the Java task ensures it is evaluated after the process has returned. If `condition` were declared at the project level before the target runs, the exit code value would not yet exist when the condition is evaluated.

### 3.3. Handling Multiple Exit Codes

An application can define multiple exit codes:

| Example Code | Application-Defined Meaning | Possible Handling |
|---|---|---|
| 0 | Success | Continue the build |
| 1 | General error | Stop the build |
| 2 | Invalid input parameters | Report configuration error |
| 10 | Optional data not found | May be ignored if business logic permits |
| 20 | Auxiliary service unavailable | Retry or stop according to policy |

The codes above are illustrative conventions, not standard Ant codes. The build file must rely on the actual contract of the invoked program.

If there are only two states—success or failure—comparing against `0` is enough. If multiple outcomes must be distinguished, create separate conditions or invoke a dedicated handling step based on the return code.

### 3.4. Note on Property Immutability

Regular Ant properties are immutable: once a property is set, subsequent declarations do not overwrite the old value. Therefore, if the same build invokes a program multiple times and reuses the same `resultproperty` name, do not assume the property will update like a mutable variable.

For example, two runs writing to `worker.exit.code` can prevent the second run from changing the already-set value. Use distinct property names for each invocation or design each run in a separate Ant invocation. This is especially important when processing multiple modules or multiple profiles in the same build.

## 4. Using `failonerror` to Decide Whether the Build Stops

### 4.1. Behavior of `failonerror`

The `failonerror` attribute controls whether Ant treats a non-zero exit code from the Java process as an error that fails the build.

~~~xml
<target name="run-required-task">
    <java classname="com.example.RequiredJob"
          fork="true"
          failonerror="true">
        <classpath>
            <pathelement location="build/classes" />
        </classpath>
    </java>
</target>
~~~

When the program returns a non-zero code, the Java task reports an error and Ant stops the build through its standard failure mechanism.

If you set:

~~~xml
<java classname="com.example.OptionalJob"
      fork="true"
      failonerror="false">
    <classpath>
        <pathelement location="build/classes" />
    </classpath>
</java>
~~~

Ant does not automatically fail the build simply because the program returned a non-zero code. The build can continue, so the author must decide whether to inspect the exit code using `resultproperty`.

### 4.2. When to Enable `failonerror=true`?

Use `failonerror="true"` when the Java step is a mandatory build requirement, for example:

- Running a code generator whose output feeds into the next compilation step.
- Running a quality-check tool where the build must stop if checks fail.
- Executing a migration or mandatory preparation step prior to packaging.
- Running a task that produces an artifact without which the release package is invalid.

If the program fails and subsequent targets continue, the build may produce incomplete artifacts or an inconsistent state.

### 4.3. When to Use `failonerror=false`?

Use `failonerror="false"` when the exit code needs custom handling logic, for example:

- One exit code indicates optional data was absent.
- Collecting results from multiple tools and then aggregating a report.
- A check step may fail, yet the build still needs to archive logs or diagnostic results.
- The build needs to distinguish configuration errors, business errors, and skipped states.

In those cases, set `resultproperty` and inspect the value immediately after the program exits. Do not disable `failonerror` and then forget to check the result, or the build could report success even though critical work failed.

## 5. Combining `timeout`, `resultproperty`, and `failonerror`

A task can use all three attributes simultaneously:

~~~xml
<target name="run-validation">
    <java classname="com.example.ValidationJob"
          fork="true"
          timeout="90000"
          failonerror="true"
          resultproperty="validation.exit.code">
        <classpath>
            <pathelement location="build/classes" />
            <fileset dir="lib" includes="*.jar" />
        </classpath>
        <arg value="--mode" />
        <arg value="strict" />
    </java>
</target>
~~~

Meaning:

- The Java process runs in a separate JVM.
- Ant limits execution time to 90,000 milliseconds, i.e., 90 seconds.
- If the process exits with a non-zero code, the build fails due to `failonerror`.
- If the process completes normally, the result code is written to the property if it has not been set yet.

In this case, `failonerror="true"` is appropriate when any non-zero code is always an error. If special codes must be handled, set `failonerror` to `false` and inspect `resultproperty` using `condition` or other logic.

A timeout is a situation where the process is terminated for exceeding the limit, not a normal business exit code intentionally returned by the application. Check for timeout messages separately in the log.

## 6. Distinguishing Application Errors, Timeouts, and Launch Errors

Not all failures in a Java task are the same kind. When reading logs, distinguish:

| Situation | What Happens | Handling |
|---|---|---|
| Application returns code 0 | Process ends successfully according to application convention | Continue the build |
| Application returns non-zero code | Application reports an error or special status | Use `failonerror` or `resultproperty` to handle |
| Timeout exceeded | Ant terminates the process for exceeding time limit | Investigate why it ran long; consider an appropriate timeout |
| Unable to launch JVM | Missing executable, wrong JDK, or process-creation error | Check `JAVA_HOME`, executable, permissions, and environment |
| JVM starts but class not found | Incorrect classpath or class name | Check `classname`, classpath, and artifacts |
| Error in Ant's JVM when not forked | Class running in Ant's process throws an exception or alters state | Inspect stack trace and consider forking for isolation |

`failonerror` primarily determines Ant's reaction to a non-zero exit code from a forked program. When not forked, Java errors such as exceptions or execution errors in Ant's JVM may be reported directly by the task; do not expect a process exit code to inspect via `resultproperty`.

If the JVM fails to launch or the classpath is wrong, the task may fail before the application returns any exit code. That is a launch or configuration error, not a business error reported by the application via an exit code.

## 7. Collecting stdout and stderr While the Program Runs

Exit codes indicate the outcome at the process level, but logs usually need detailed content to explain the cause. The Java task supports output redirection attributes such as `output`, `error`, `outputproperty`, `errorproperty`, and `logError` depending on usage.

Example writing output to files:

~~~xml
<target name="run-and-log">
    <java classname="com.example.BatchJob"
          fork="true"
          timeout="120000"
          failonerror="false"
          resultproperty="batch.exit.code"
          output="build/logs/batch-output.log"
          error="build/logs/batch-error.log">
        <classpath>
            <pathelement location="build/classes" />
        </classpath>
    </java>
</target>
~~~

Create the log directory before running:

~~~xml
<mkdir dir="build/logs" />
~~~

You can place the `mkdir` task in a dependency target of `run-and-log` to ensure ordering.

`output` and `error` help distinguish normal messages from error messages if the program writes them to their respective streams. Some applications write everything to stdout or use a logging framework that writes directly to its own files; in that case, configure the application's logging to retain sufficient information.

Avoid capturing huge outputs into properties unnecessarily. Properties reside in Ant's memory and suit small data; for long logs, writing to files is easier to manage.

## 8. Impact of `spawn=true`

The Java task has a `spawn` attribute to launch a detached process:

~~~xml
<java classname="com.example.BackgroundService"
      fork="true"
      spawn="true">
    <classpath>
        <pathelement location="build/classes" />
    </classpath>
</java>
~~~

When `spawn` is enabled:

- Ant launches the process and does not wait for the program to finish as in normal forking.
- You cannot capture the process's exit code in the usual way.
- You cannot use the task's normal output or input redirection mechanisms.
- Ant cannot control the program's lifecycle as a build step that must finish before continuing.

Therefore, do not use `spawn` for compilation, testing, validation, or artifact-generation steps where the build needs the result before proceeding. If you need to run a background service for integration tests, use an explicit lifecycle management mechanism: start the service, wait for readiness, run tests, and stop the service in a cleanup step.

Do not combine `spawn` with the expectation that `timeout` or `resultproperty` will monitor the process until completion. When you need a timeout and exit code, use `fork="true"` without `spawn`.

## 9. Complete Example: Running a Task, Checking the Exit Code, and Saving Logs

The following example runs a data validation program. The program has a 2-minute limit, output and error are saved separately, and the build fails if the exit code is non-zero:

~~~xml
<project name="java-process-control" default="validate" basedir=".">

    <property name="build.dir" location="${basedir}/build" />
    <property name="classes.dir" location="${build.dir}/classes" />
    <property name="logs.dir" location="${build.dir}/logs" />
    <property name="job.timeout.ms" value="120000" />

    <target name="prepare">
        <mkdir dir="${logs.dir}" />
    </target>

    <target name="validate" depends="prepare">
        <java classname="com.example.ValidationJob"
              fork="true"
              timeout="${job.timeout.ms}"
              failonerror="false"
              resultproperty="validation.exit.code"
              output="${logs.dir}/validation.out.log"
              error="${logs.dir}/validation.err.log">
            <classpath>
                <pathelement location="${classes.dir}" />
                <fileset dir="${basedir}/lib" includes="*.jar" />
            </classpath>
            <arg value="--strict" />
        </java>

        <condition property="validation.succeeded">
            <equals arg1="${validation.exit.code}" arg2="0" />
        </condition>

        <fail unless="validation.succeeded"
              message="Validation failed with exit code ${validation.exit.code}. See ${logs.dir}." />
    </target>

</project>
~~~

Workflow:

1. The `prepare` target creates the log directory.
2. Ant launches `ValidationJob` in a separate JVM.
3. The process is limited to 120,000 milliseconds.
4. stdout and stderr are written to two files.
5. Ant stores the result code in `validation.exit.code`.
6. `condition` determines whether the result code equals `0`.
7. The `fail` task stops the build if validation did not succeed.

In this example, `failonerror` is set to `false` because the build wants to inspect the result code itself and produce a custom message. If any non-zero code is always an error and no special handling is needed, you can set `failonerror` to `true` and omit `condition`/`resultproperty`.

If the process exceeds the timeout or cannot start, the Java task may fail before the `condition` section runs. In that case, read Ant's message and any generated logs to distinguish a timeout from an application-returned error code.

## 10. Handling Multiple Java Steps in the Same Build

When a build invokes multiple programs, name properties and logs per step:

~~~xml
<target name="run-importer">
    <java classname="com.example.Importer"
          fork="true"
          timeout="60000"
          failonerror="false"
          resultproperty="importer.exit.code">
        <classpath>
            <pathelement location="build/classes" />
        </classpath>
    </java>
</target>

<target name="run-validator" depends="run-importer">
    <java classname="com.example.Validator"
          fork="true"
          timeout="90000"
          failonerror="false"
          resultproperty="validator.exit.code">
        <classpath>
            <pathelement location="build/classes" />
        </classpath>
    </java>
</target>
~~~

This illustrates naming a separate property per step. In a real build, define the policy when `importer` returns an error code: if `validator` must not run when import fails, inspect `importer.exit.code` and use `fail` before moving to the `validator` target.

Do not reuse a shared `resultproperty` across multiple invocations in the same Ant project, because properties do not act like mutable variables. Distinct names ensure logs and error messages identify the exact program.

If steps can run independently, you can design an aggregate target to run them sequentially and collect statuses. If one step is a prerequisite for the next, express the relationship with `depends` and verify the result before executing the next step.

## 11. Deciding Between `failonerror` and `resultproperty`

| Requirement | Recommended Configuration | Reason |
|---|---|---|
| Any non-zero code must fail the build | `fork="true" failonerror="true"` | Ant stops immediately when the program reports an error |
| Need to print exit code before stopping | `failonerror="false" resultproperty="..."` followed by `<fail>` | The build controls the error message |
| Specific exit codes are allowed to continue | `failonerror="false" resultproperty="..."` and conditions per code | Can distinguish business statuses |
| Program may hang | `fork="true" timeout="..."` | Ant limits execution time |
| Run background service without waiting for result | `fork="true" spawn="true"` | Ant returns control immediately after launch |
| Need to know if background program is ready | Do not rely solely on `spawn` | Requires a separate health check or readiness probe |

When choosing, ask: Does the build need to wait for the program to finish? Is the exit code needed? If the code is non-zero, is continuing allowed? Is there a time limit? The answers determine the appropriate combination of attributes.

## 12. Common Errors and How to Fix Them

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Timeout has no effect | `fork="true"` not enabled or timeout in wrong unit | Enable fork and enter timeout in milliseconds |
| Build continues even though program returns non-zero code | `failonerror="false"` without checking `resultproperty` | Enable `failonerror` or inspect the exit code and use `fail` |
| No `resultproperty` set | Not forked, process did not exit normally, or property already set earlier | Check fork, process lifecycle, and use a fresh property name |
| Exit code from later run does not change | Ant properties are immutable; `resultproperty` name already had a value | Use a separate property per invocation or a separate Ant invocation |
| Build stops before `condition` inspects exit code | `failonerror` is enabled or timeout/launch failure occurred | Use `failonerror=false` if handling normal codes yourself; investigate timeouts separately |
| Output not written to file | Destination directory missing, task spawned, or app writes its own logs | Create directory first, do not spawn, and check logging config |
| Child processes keep running after timeout | Application spawned child processes or detached services | Manage process trees/services in the application or runtime environment |
| Build reports error even though Java class ran fine | Exception in Ant's JVM, wrong classpath, or launch error | Inspect stack trace; distinguish forked vs in-process execution |
| Build does not wait for application to finish | `spawn` was enabled | Disable `spawn` if the result is required for the build to continue |

When troubleshooting, inspect Ant's log along with the application's stdout/stderr. The exit code only indicates the overall outcome; detailed error messages are usually in the program logs or stack trace.

## 13. Principles for Reliable Operation

- Use `fork="true"` when you need a timeout or the exit code of an independent process.
- Specify `timeout` in milliseconds and choose a limit appropriate for the environment.
- Use `failonerror="true"` when any non-zero code is always a build-failing error.
- Use `resultproperty` together with `failonerror="false"` when you need to analyze the exit code before deciding.
- Check `resultproperty` immediately after the Java task; remember that Ant properties are immutable.
- Distinguish timeouts, JVM launch failures, and error codes returned by the application itself.
- Do not use `spawn` for steps where the build must wait, inspect output, or collect exit codes.
- Write stdout/stderr to files when diagnostics are needed, and create the log directory first.
- Manage child processes and background services with a dedicated lifecycle mechanism.
- Check the exit code of the overall Ant command in CI so the pipeline receives the accurate build status.

Managing `timeout`, `resultproperty`, and `failonerror` helps Ant builds accurately reflect the status of invoked Java programs. When forked processes are time-bounded, exit codes are inspected, and errors are handled intentionally, downstream targets run only when required conditions are met.
