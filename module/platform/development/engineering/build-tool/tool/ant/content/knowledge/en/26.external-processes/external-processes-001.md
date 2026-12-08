# Calling System Tools with exec in Apache Ant

In a build process, not every task is performed by Ant's built-in Java tasks. A build may need to invoke Git to retrieve version information, run an external compiler, execute a deployment script, call a source code checker, or run a packaging program provided by the system.

Apache Ant provides the `<exec>` task to launch an external program and connect it to the buildfile. This task lets you choose the executable, pass arguments, set the working directory, configure environment variables, redirect stdin/stdout/stderr, set a timeout, and handle exit codes.

The key point is that `<exec>` launches the specified program directly. It does not automatically interpret shell syntax such as pipes, redirects, shell variables, or command chaining operators. When those features are needed, you must invoke a shell explicitly and pass the command string to the shell.

## 1. When to Use the exec Task?

The `exec` task is suitable when the build needs to run an independent program outside Ant, for example:

- Calling Git to get the commit hash or check the working tree.
- Running a Java, Node.js, Python, or external compiler program.
- Calling packaging, deployment, or environment-checking scripts.
- Running command-line tools such as `zip`, `tar`, `curl`, or internal CLIs.
- Launching a system utility to generate data or convert files.

Simple example:

~~~xml
<target name="show-java-version">
    <exec executable="java">
        <arg value="-version" />
    </exec>
</target>
~~~

Run:

~~~bash
ant show-java-version
~~~

Ant launches the `java` program and passes the `-version` argument. Process output is forwarded to Ant's log by default.

The `exec` task always runs a separate operating system process. This differs from the `java` task when `fork=false`, where a Java class can run directly inside the JVM orchestrating Ant.

## 2. Basic Structure of the exec Task

General structure:

~~~xml
<exec executable="path-or-program-name"
      dir="working-directory"
      failonerror="true">
    <arg value="first-argument" />
    <arg value="second-argument" />
</exec>
~~~

Main components:

| Component | Role |
|---|---|
| executable | Program to launch |
| dir | Current working directory of the child process |
| arg | An argument passed to the program |
| env | Environment variables added or modified for the child process |
| failonerror | Whether to fail the build when the program returns a non-zero exit code |
| failifexecutionfails | Whether to fail the build if Ant cannot launch the program |
| resultproperty | Property receiving the process exit code |
| timeout | Execution time limit, in milliseconds |
| output / error | Files receiving stdout and stderr |
| outputproperty / errorproperty | Properties receiving stdout and stderr |
| input / inputstring | File or string supplied to stdin |
| spawn | Launch a background process without waiting for the result in the normal way |

An `exec` task may only need `executable` and `arg`. Other attributes should be added when the workflow actually needs to control the directory, environment, timing, or output.

## 3. Choosing the executable

The `executable` attribute specifies the program Ant needs to invoke. You can use the program name if it is in the `PATH` of the environment running Ant:

~~~xml
<exec executable="git">
    <arg value="--version" />
</exec>
~~~

Or specify an absolute path:

~~~xml
<exec executable="/usr/bin/git">
    <arg value="--version" />
</exec>
~~~

On Windows:

~~~xml
<exec executable="C:/Program Files/Git/bin/git.exe">
    <arg value="--version" />
</exec>
~~~

Use an absolute path when the build requires a specific tool version or when the CI environment has multiple installations. If you use short names like `git`, `java`, or `node`, the result depends on the `PATH` received by the Ant process.

### 3.1. executable Is Not the Entire Command Line

Do not put both the command and arguments into `executable` as a single string:

~~~xml
<!-- Not recommended -->
<exec executable="git status --short" />
~~~

Ant expects `executable` to be the program to launch. Arguments should be declared separately using `arg`:

~~~xml
<exec executable="git">
    <arg value="status" />
    <arg value="--short" />
</exec>
~~~

This separation helps Ant pass each argument with accurate boundaries, especially when an argument contains spaces or special characters.

## 4. Passing Arguments with arg

The nested `arg` element defines the program's arguments. The safest and most readable approach is usually to use one `arg value` per argument.

Example calling Git:

~~~xml
<exec executable="git" dir=".">
    <arg value="log" />
    <arg value="-1" />
    <arg value="--oneline" />
</exec>
~~~

The program receives three separate arguments: `log`, `-1`, and `--oneline`.

### 4.1. Using value for Arguments with Spaces

If an argument contains spaces, place the entire value inside a single `arg`:

~~~xml
<exec executable="git">
    <arg value="log" />
    <arg value="--format=%h %s" />
</exec>
~~~

Ant passes `--format=%h %s` as a single argument. There is no need to manually add shell quotes around the value because Ant is passing the argument directly to the executable.

Example calling a tool that takes a path containing spaces:

~~~xml
<exec executable="java">
    <arg value="-jar" />
    <arg value="tools/report generator.jar" />
    <arg value="build/reports" />
</exec>
~~~

The argument `tools/report generator.jar` remains a single argument. This is why `value` should be preferred over concatenating the entire command line into one string.

### 4.2. Using line When Parsing an Argument String

`arg` supports the `line` attribute to pass a line containing multiple arguments:

~~~xml
<exec executable="git">
    <arg line="status --short --branch" />
</exec>
~~~

Ant parses the line into arguments according to the task's rules. This approach is shorter, but handling spaces and quotes can be harder to read. For paths or values with complex spaces, use separate `arg value` elements.

Do not confuse `line` with shell syntax. Writing pipes or redirects into `line` does not cause Ant to automatically launch a shell.

### 4.3. Passing Option Arguments

CLIs often use arguments in the form `--name value` or `--name=value`. Both can be passed with `arg`:

~~~xml
<exec executable="tool">
    <arg value="--output" />
    <arg value="build/result.json" />
    <arg value="--format=json" />
</exec>
~~~

Consult the invoked program's documentation to see which argument form it requires. Ant does not interpret the meaning of those arguments.

## 5. Setting the Working Directory with dir

The `dir` attribute specifies the current working directory of the child process. It affects how the program resolves relative paths it receives.

Example:

~~~xml
<exec executable="git" dir="modules/service">
    <arg value="status" />
    <arg value="--short" />
</exec>
~~~

Git runs in `modules/service`, so it inspects the repository and files in the context of that directory.

Another example calling a script in the `tools` directory:

~~~xml
<exec executable="python" dir="tools">
    <arg value="generate.py" />
    <arg value="--input" />
    <arg value="../config/api.yml" />
    <arg value="--output" />
    <arg value="../build/generated" />
    <env key="PYTHONUTF8" value="1" />
</exec>
~~~

Relative paths in `arg` are resolved by the child process relative to the working directory, not necessarily relative to the directory containing `build.xml`. Therefore, when changing `dir`, re-verify all relative paths passed to the executable.

The path to the executable itself also needs to be clearly defined. When high stability is needed, use an absolute path or a normalized property rather than relying on unpredictable relative locations.

## 6. Passing Environment Variables with env

Some tools take configuration from environment variables such as `JAVA_HOME`, `PATH`, `NODE_ENV`, `LANG`, or application-specific variables. The `exec` task supports the nested `env` element.

Example:

~~~xml
<exec executable="node" dir="tools" failonerror="true">
    <env key="NODE_ENV" value="production" />
    <env key="APP_VERSION" value="1.4.0" />
    <arg value="build.js" />
</exec>
~~~

The Node process receives the two environment variables set prior to execution.

You can set a regular variable with `value`:

~~~xml
<env key="MODE" value="production" />
~~~

For variables containing a list of paths such as `PATH`, use the `path` attribute so Ant handles the separator appropriate for the operating system:

~~~xml
<env key="PATH" path="/opt/tools/bin" />
~~~

By default, the child process inherits Ant's environment and then receives the variables declared in nested `env` elements. The `newenvironment="true"` attribute requests creating a new environment from only the `env` declarations, without inheriting all existing variables:

~~~xml
<exec executable="tool" newenvironment="true">
    <env key="PATH" path="/opt/tools/bin" />
    <env key="LANG" value="C.UTF-8" />
    <arg value="--version" />
</exec>
~~~

When enabling `newenvironment`, you must supply every environment variable the program needs, including `PATH` or other system variables if required. If missing, the program may fail to start or behave unexpectedly.

Do not hard-code passwords, tokens, or secrets directly in the buildfile. Use a secret store or the CI's environment variable mechanism, and limit printing the environment to logs.

## 7. Redirecting stdin, stdout, and stderr

A command-line program may receive data from stdin, print results to stdout, and write errors to stderr. The `exec` task allows configuring these streams.

### 7.1. Sending Data via stdin

Use `input` to read data from a file:

~~~xml
<exec executable="python" input="config/request.json">
    <arg value="tools/process_request.py" />
</exec>
~~~

Or use the `inputstring` attribute for short data:

~~~xml
<exec executable="tools/validator"
      inputstring="sample input">
    <arg value="--stdin" />
</exec>
~~~

When multiple lines are needed, an `input` file is usually clearer and easier to reuse. Do not use `input` and `inputstring` simultaneously in the same task.

### 7.2. Writing stdout to a File

The `output` attribute specifies the file that receives stdout:

~~~xml
<exec executable="git" output="build/git-status.txt">
    <arg value="status" />
    <arg value="--short" />
</exec>
~~~

If the `build` directory does not yet exist, create it beforehand with `mkdir`.

### 7.3. Writing stderr Separately

The `error` attribute specifies the file that receives stderr:

~~~xml
<exec executable="tool"
      output="build/tool.out"
      error="build/tool.err">
    <arg value="validate" />
</exec>
~~~

When `error` or `errorproperty` is not set separately, stderr may be merged into the output destination. If you need to separate results and error messages, declare both destinations.

### 7.4. Capturing Output into a Property

You can store stdout and stderr in properties:

~~~xml
<exec executable="git"
      outputproperty="git.commit"
      errorproperty="git.error">
    <arg value="rev-parse" />
    <arg value="--short" />
    <arg value="HEAD" />
</exec>

<echo message="Commit: ${git.commit}" />
~~~

Properties only get their values after the process finishes. Standard Ant properties are immutable, so if a property with the same name was already set earlier, the new result will not replace it.

### 7.5. Appending with append

The `append` attribute controls how output/error files are written:

~~~xml
<exec executable="tool"
      output="build/logs/tool.log"
      append="true">
    <arg value="run" />
</exec>
~~~

`append="true"` appends new content to the end of the file. The default value `false` overwrites the old content. This attribute applies to `output`/`error` files, not to appending strings to a property.

## 8. Handling Exit Codes with failonerror and resultproperty

After a program finishes, the operating system returns an exit code. By common convention, `0` means success and a non-zero value indicates an error status or a special result. However, the exact meaning depends on the invoked program.

The `exec` task has two attributes that must be distinguished:

- `failonerror` determines whether the build fails when the process returns a non-zero exit code.
- `failifexecutionfails` determines whether the build fails if Ant cannot launch the process.

Two different situations:

1. Ant cannot find the executable or cannot create the process: the program never ran.
2. Ant successfully launched the program, but the program exited with a non-zero code: the process ran and reported an error itself.

By default `failonerror` is `false`, so a non-zero exit code does not automatically fail the build. By default `failifexecutionfails` is `true`, so a launch failure usually fails the task.

### 8.1. Failing the Build When the Command Fails

For mandatory steps such as compiling with an external compiler or verifying artifacts, set `failonerror="true"`:

~~~xml
<exec executable="git" failonerror="true">
    <arg value="diff" />
    <arg value="--check" />
</exec>
~~~

If Git returns a non-zero code, the target and build can fail immediately. This approach is appropriate when the check step is a mandatory condition to continue the pipeline.

### 8.2. Saving the Exit Code for Custom Handling

If you want the build to continue to report or perform cleanup, set `resultproperty` and keep `failonerror=false`:

~~~xml
<exec executable="tool"
      failonerror="false"
      resultproperty="tool.exit">
    <arg value="validate" />
</exec>

<echo message="Tool exit code: ${tool.exit}" />

<condition property="tool.success">
    <equals arg1="${tool.exit}" arg2="0" />
</condition>

<fail unless="tool.success"
      message="External validation failed." />
~~~

In the example, Ant stores the exit code in `tool.exit`. The `condition` task sets the `tool.success` property if the code is `0`. The `fail` task then fails the build if the condition is not met.

This approach allows inserting log-collection or report-saving steps before stopping the build.

### 8.3. Unable to Launch the executable

The `failifexecutionfails` attribute controls launch errors:

~~~xml
<exec executable="optional-tool"
      failifexecutionfails="false"
      failonerror="false"
      resultproperty="optional-tool.exit">
    <arg value="--version" />
</exec>
~~~

This configuration lets you ignore certain execution errors. However, if Ant cannot create the process, `resultproperty` may not be set as a valid exit code. Therefore, do not rely on it as a guarantee that `resultproperty` is always populated.

Only set `failifexecutionfails="false"` when the tool is truly optional and the build has a branch handling the case where the tool does not exist. For compilers, validators, or mandatory artifact-generation tools, keep the default `failifexecutionfails="true"`.

## 9. Limiting Execution Time with timeout

A tool may hang waiting for input, a network connection, or a deadlock. The `timeout` attribute limits the running time of the process, in milliseconds.

Example with a 60-second limit:

~~~xml
<exec executable="python"
      dir="tools"
      timeout="60000"
      failonerror="true">
    <arg value="integration_check.py" />
</exec>
~~~

If the process runs past the time limit, Ant terminates the process according to the task's timeout mechanism and reports an execution error. Timeout does not replace exit-code checking: a process that exits early with a non-zero code still needs to be handled via `failonerror` or `resultproperty`.

Choose the timeout according to the tool's characteristics:

- Version-display commands usually need only a few seconds.
- Static checks or file conversions may need a few minutes.
- Network tasks need enough time for connections, but must have a limit so CI does not wait indefinitely.

If the tool has its own timeout, you can configure both Ant's timeout and the tool's internal timeout. Ant's timeout serves as a final safeguard so a process does not hold up the build for too long.

## 10. Running Background Processes with spawn

By default, `exec` waits for the process to finish before continuing the target. Set `spawn="true"` to launch a background process and return control to Ant without waiting for the process to complete:

~~~xml
<exec executable="java" spawn="true">
    <arg value="-jar" />
    <arg value="tools/local-server.jar" />
</exec>
~~~

This approach can be used when you need to start a local service for an external workflow. However, `spawn` is not suitable if the build needs to read the exit code, wait for output to finish, or check results before running the next target.

Capturing stdin, stdout, stderr, and `resultproperty` depends on Ant tracking the process. When `spawn=true`, normal I/O redirection and result-collection workflows cannot be used like a synchronous command. Check the documentation for your Ant version before combining related attributes.

A background process can also keep running after the Ant target ends. The buildfile needs a way to stop the process or manage the service lifecycle; otherwise subsequent builds may collide on occupied ports or resources.

If you need to run tests, a validator, or a compiler and must know success/failure, keep `spawn=false` (the default).

## 11. Invoking a Shell When Pipes, Redirects, or Command Chaining Are Needed

The `exec` task does not handle shell syntax by itself. The following example will not work as expected:

~~~xml
<exec executable="git status --short | grep modified" />
~~~

Ant will try to find an executable whose name contains that entire string. To use pipes, you need to invoke a shell explicitly.

### 11.1. Invoking a Shell on Linux/macOS

Example using `sh -c`:

~~~xml
<exec executable="/bin/sh" dir="." failonerror="true">
    <arg value="-c" />
    <arg value="git status --short | grep modified" />
</exec>
~~~

The command after `-c` is parsed by the shell, so the pipe takes effect.

### 11.2. Invoking a Shell on Windows CMD

Example using `cmd.exe /c`:

~~~xml
<exec executable="cmd.exe" failonerror="true">
    <arg value="/c" />
    <arg value="ver" />
</exec>
~~~

CMD built-in commands such as `dir`, `copy`, or `set` are not always standalone executables. They need to be invoked via `cmd.exe /c`.

### 11.3. Invoking PowerShell

If PowerShell syntax is needed, invoke `powershell.exe` or `pwsh.exe` depending on the environment:

~~~xml
<exec executable="powershell.exe" failonerror="true">
    <arg value="-NoProfile" />
    <arg value="-NonInteractive" />
    <arg value="-Command" />
    <arg value="Get-ChildItem -File | Select-Object -ExpandProperty Name" />
</exec>
~~~

In environments with PowerShell 7, `pwsh` can be used instead of `powershell.exe`. Verify that the executable is on `PATH` or specify an explicit path.

### 11.4. Shells Change How Quotes and Special Characters Are Handled

When passing a command through a shell, there are multiple parsing layers:

1. XML reads attributes and entities.
2. Ant parses `arg`.
3. The shell parses the string after `-c`, `/c`, or `-Command`.
4. The final program receives the arguments.

Therefore, quoting and escaping must be valid for both XML and the shell. If pipes or redirects are not needed, invoking the executable directly with `arg value` is simpler and less error-prone.

Do not concatenate user-supplied data into a shell string without validation. Characters such as `;`, `|`, `&`, `$`, quotes, or parentheses can carry control meaning in the shell. For regular data arguments, pass them via `arg value` to avoid shell interpretation.

## 12. Selecting Commands by Operating System

A build may run on Windows, Linux, or macOS. If executables differ by operating system, you can use the `os` condition of the `exec` task or separate targets.

Example illustrating two commands by operating system:

~~~xml
<target name="show-platform">
    <exec executable="cmd.exe" os="Windows 10">
        <arg value="/c" />
        <arg value="ver" />
    </exec>

    <exec executable="/bin/uname" os="Linux">
        <arg value="-a" />
    </exec>
</target>
~~~

The operating system name is matched by Ant against the system information provided by the JVM. Names may differ across Windows or JDK versions, so verify the actual value if filtering with the `os` attribute.

Another approach is to use `condition` to set properties by operating system, then dispatch separate targets. For cross-platform builds, avoid writing a long shell command trying to handle every operating system in a single string.

If a Java tool or cross-platform CLI can be used, prefer it to reduce the number of configuration branches.

## 13. Controlling Executables Found in PATH

When `executable` is just a short name like `git`, Ant and the operating system must locate the program in `PATH`. This is convenient, but can cause the build to pick up the wrong version.

The `exec` task has the `resolveExecutable` attribute to instruct Ant to resolve the executable via `PATH` to an actual path. This option has been available since Ant 1.6.3 and defaults to `false`.

Example:

~~~xml
<exec executable="git" resolveExecutable="true">
    <arg value="--version" />
</exec>
~~~

If a fixed tool version is needed, a more reliable approach is to configure an absolute path via a property or explicitly configure CI's `PATH`. `resolveExecutable` helps locate the program, but does not check its version or guarantee that it meets project requirements.

You can store the tool path in a property:

~~~xml
<property name="git.executable" value="git" />

<exec executable="${git.executable}" failonerror="true">
    <arg value="rev-parse" />
    <arg value="--short" />
    <arg value="HEAD" />
</exec>
~~~

When needed, the build can accept the property from the command line or a configuration file to specify a different executable.

## 14. Practical Example: Getting the Commit Hash and Writing to a Version File

A release process may write the commit hash into a metadata file for artifact traceability.

~~~xml
<project name="inventory" default="build-metadata" basedir=".">
    <property name="build.dir" location="build" />
    <property name="metadata.file"
              location="${build.dir}/build-info.txt" />

    <target name="build-metadata">
        <mkdir dir="${build.dir}" />

        <exec executable="git"
              dir="."
              failonerror="true"
              outputproperty="git.commit">
            <arg value="rev-parse" />
            <arg value="HEAD" />
        </exec>

        <echo file="${metadata.file}"
              message="commit=${git.commit}" />
    </target>
</project>
~~~

The `git` task runs in the repository directory and returns the commit hash via stdout. Ant stores the output in the `git.commit` property, and then the `echo` task writes the metadata to the file.

If the repository is not Git or the build is run from a source archive without a `.git` directory, the `exec` task will fail. If Git is only optional, check the condition before invoking or design a clear fallback branch.

You can extend the metadata with version, build timestamp, or branch name, but do not include secrets or sensitive internal paths in public artifacts.

## 15. Practical Example: Calling an External Compiler or Packaging Tool

Suppose a project needs to run a CLI tool to generate schema files:

~~~xml
<target name="generate-schema">
    <mkdir dir="build/generated" />

    <exec executable="schema-tool"
          dir="."
          timeout="120000"
          failonerror="true">
        <arg value="generate" />
        <arg value="--input" />
        <arg value="src/main/schema" />
        <arg value="--output" />
        <arg value="build/generated" />
        <arg value="--language" />
        <arg value="java" />
    </exec>
</target>
~~~

This target only completes when `schema-tool` exits successfully. If the tool returns a non-zero code, the build stops because `failonerror=true`. If the tool fails to launch, the default `failifexecutionfails` also fails the task.

You can add `output` and `error` to save separate logs:

~~~xml
<exec executable="schema-tool"
      dir="."
      timeout="120000"
      failonerror="true"
      output="build/logs/schema.stdout.log"
      error="build/logs/schema.stderr.log">
    <arg value="generate" />
    <arg value="--input" />
    <arg value="src/main/schema" />
    <arg value="--output" />
    <arg value="build/generated" />
</exec>
~~~

Create `build/logs` before calling the task. The executable path and arguments must match the tool's actual CLI.

## 16. Practical Example: Calling Scripts by Operating System

If a project has different deployment scripts for Windows and Linux, you can separate the targets:

~~~xml
<target name="deploy-linux">
    <exec executable="/bin/sh" dir="." failonerror="true">
        <arg value="scripts/deploy.sh" />
        <arg value="staging" />
    </exec>
</target>

<target name="deploy-windows">
    <exec executable="cmd.exe" dir="." failonerror="true">
        <arg value="/c" />
        <arg value="scripts\deploy.bat staging" />
    </exec>
</target>
~~~

The corresponding target needs to be selected based on the environment. If using a `.bat` script, invoke it via `cmd.exe /c`. If using a shell script, invoke it via `/bin/sh` or an appropriate interpreter.

For scripts that take multiple arguments, pass each `arg value` separately when not using a shell. If invoking via `/c` or `-c`, the shell may re-parse the string and quoting must follow its rules.

## 17. Common Pitfalls

### 17.1. Ant Reports Executable Not Found

Check the program name, the Ant process's `PATH`, execute permissions, and the absolute path. On Windows, verify the `.exe`, `.cmd`, or `.bat` extension and invoke the appropriate shell when needed.

### 17.2. Arguments with Spaces Are Split Incorrectly

Use one `arg value` per argument. Avoid putting the entire command line in `executable` or using `line` for paths with complex spaces.

### 17.3. Pipes or Redirects Do Not Work

Ant does not launch a shell automatically. Invoke `/bin/sh -c`, `cmd.exe /c`, or `PowerShell -Command` when shell syntax is genuinely needed.

### 17.4. Command Runs in the Wrong Directory

Set `dir` explicitly and verify relative paths received by the program. The working directory of the child process may differ from the directory containing the buildfile.

### 17.5. Build Does Not Fail Even Though the Tool Returned Non-Zero

By default `failonerror=false`. Set `true` if a mandatory step must succeed, or use `resultproperty` to inspect the exit code and call `fail` in a later step.

### 17.6. Build Fails Even Though the Program Returned No Error Code

If Ant cannot launch the executable, `failifexecutionfails` defaults to `true` and fails the task. This is different from the program running to completion and returning a non-zero code.

### 17.7. Process Runs Forever

Set `timeout` as needed. Also check whether the program is waiting on stdin, a network connection, or an external service.

### 17.8. Output Property Has No Value

The property is set after the process finishes and can only be set if the task actually captures output. Use a new property name for each run; standard Ant properties are immutable.

### 17.9. newenvironment Causes Tools Not to Be Found

When `newenvironment=true`, the process does not inherit Ant's full environment variables. Declare `PATH` and any required variables using nested `env`.

### 17.10. Using spawn and Waiting for resultproperty

`spawn` runs a background process and returns control immediately. The build cannot use the normal exit-code collection workflow for a process that has not completed. Keep `spawn=false` if results are needed.

## 18. Best Practices for Integrating System Tools

- **Call executables directly when possible.** Use `executable` and `arg value` instead of concatenating a shell string.
- **Only invoke a shell when shell syntax is needed.** Pipes, redirects, shell variables, and command chaining require an explicit interpreter.
- **Separate executable and arguments.** Each `arg value` is a clear argument, especially for paths with spaces.
- **Set `dir` explicitly.** Helps the tool locate inputs and outputs relative to a stable working directory.
- **Pass environment variables intentionally.** Only use `newenvironment=true` when prepared to supply all required variables.
- **Fail the build when mandatory steps fail.** Use `failonerror=true` for compilers, validators, and artifact-generating tools.
- **Distinguish launch failures from exit codes.** `failifexecutionfails` handles inability to create the process; `failonerror` handles non-zero exit codes.
- **Set timeouts for commands that might hang.** Choose limits appropriate to normal run times.
- **Save output when diagnostics are needed.** Separate stdout and stderr if the two streams serve different purposes.
- **Do not use `spawn` for steps whose results are needed.** Synchronous builds make ordering and error handling easier to control.
- **Do not put secrets in command lines or logs.** Use CI secret mechanisms and avoid echoing sensitive variables.
- **Verify tools in CI.** Confirm executable, version, and execute permissions in the exact build environment.
- **Keep OS-specific branches minimal.** If a cross-platform CLI can be used, avoid maintaining nearly identical scripts.
- **Document installation requirements.** Clearly record external tools, minimum versions, and path configuration.

## 19. Conclusion

The `<exec>` task allows Apache Ant to invoke system tools and external programs within a build process. The `executable` attribute specifies the program, nested `arg` passes arguments, `dir` sets the working directory, and `env` configures environment variables. The `input`, `output`, `error` attributes and their corresponding properties connect stdin, stdout, and stderr to the buildfile.

To control results, use `failonerror` for non-zero exit codes, `failifexecutionfails` for failures to launch the process, `resultproperty` to store the exit code, and `timeout` to limit duration. The `exec` task does not parse shell syntax automatically; when pipes, redirects, or command chaining are needed, invoke a shell explicitly. Calling executables directly, passing separate arguments, and setting working directory and environment clearly help keep builds reproducible, safe, and easy to diagnose.

## References

- [Apache Ant Exec Task](https://ant.apache.org/manual/Tasks/exec.html)
- [Apache Ant Exec Task — Environment Variables](https://ant.apache.org/manual/Tasks/exec.html#env)
- [Apache Ant Redirector Type](https://ant.apache.org/manual/Types/redirector.html)
