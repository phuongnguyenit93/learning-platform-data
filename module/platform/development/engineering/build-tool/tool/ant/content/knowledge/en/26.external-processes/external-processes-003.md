# Configuring executable, dir, environment, and OS Conditions

Apache Ant is commonly used to compile, test, and package Java, but a build process may also need to invoke external programs: Git, Docker, a deployment script, a code generator, or a specialized CLI. The `<exec>` task allows Ant to launch an external process and pass it the command, working directory, environment variables, and arguments.

When a build runs across multiple machines or operating systems, four configuration areas must be clearly understood:

- `executable`: the program or script to run.
- `dir`: the current working directory of the child process.
- `env` and `newenvironment`: the environment variables passed to the process.
- `os` or the `<os>` condition: restricting commands to the current operating system.

Configuring these parts properly prevents the build from implicitly depending on a terminal directory, `PATH`, or the private setup of a single developer machine.

## 1. Basic Structure of the exec Task

Example calling Git to retrieve its version:

```xml
<target name="show-git-version">
    <exec executable="git" failonerror="true">
        <arg value="--version"/>
    </exec>
</target>
```

The `<exec>` task launches the `git` program with the `--version` argument. `failonerror="true"` tells Ant to fail the build if the program returns a non-zero exit code.

A full invocation might look like:

```xml
<exec executable="tools/release-checker"
      dir="${basedir}"
      failonerror="true"
      timeout="60000">
    <arg value="--artifact"/>
    <arg file="${basedir}/dist/app.jar"/>
    <arg value="--mode"/>
    <arg value="verify"/>
</exec>
```

In the example, Ant runs the executable in the project directory, passes the artifact path and verification mode, and sets a 60-second timeout. Arguments are declared as separate elements to preserve token boundaries, even when paths contain spaces.

## 2. Configuring executable

The `executable` attribute specifies the command name or path to the program to launch. Example:

```xml
<exec executable="java" failonerror="true">
    <arg value="-version"/>
</exec>

<exec executable="git" failonerror="true">
    <arg value="status"/>
    <arg value="--short"/>
</exec>
```

If the program is already in the `PATH` of the environment running Ant, you can use command names like `java`, `git`, or `docker`. If the program resides in a project-specific location, you can specify the path:

```xml
<property name="tool.dir" location="${basedir}/tools"/>

<exec executable="${tool.dir}/release-checker.exe"
      dir="${basedir}"
      failonerror="true">
    <arg value="--check"/>
</exec>
```

Executable paths may differ across Windows, Linux, and macOS. When a project provides per-platform scripts, put the paths in separate properties and choose the target matching the operating system.

Do not combine both the command and arguments into `executable`. The program to run belongs in `executable`; its parameters go inside `<arg>`. This lets Ant pass arguments directly without relying on shell string parsing.

## 3. Passing Arguments to the Child Process

Each `<arg value="..."/>` represents a single argument. Example:

```xml
<exec executable="java" failonerror="true">
    <arg value="-jar"/>
    <arg file="${basedir}/tools/report-generator.jar"/>
    <arg value="--output"/>
    <arg file="${basedir}/build/reports"/>
</exec>
```

The task passes four separate arguments to the `java` executable. `file` is suitable when the argument is a path because Ant handles it as a path value, even when it contains spaces.

Some commonly used attributes of nested `<arg>`:

| Attribute | Purpose |
|---|---|
| `value` | Passes a single argument with the specified value |
| `file` | Passes a file path as a single argument |
| `path` | Converts a path into a string using the platform's path separator |
| `pathref` | Uses a path already declared with `id` |
| `line` | Parses a line into multiple arguments |

Prefer `value` or `file` for individual tokens. `line` is shorter, but requires care with quoting and tokenization rules. Do not add double quotes just to preserve a string with spaces when already using `value` or `file`; Ant passes each `<arg>` element as an independent argument.

## 4. Setting the Working Directory with dir

The `dir` attribute defines the working directory (current working directory) of the child process. Relative paths that the external program opens itself are normally resolved from this directory.

```xml
<exec executable="git"
      dir="${basedir}"
      failonerror="true">
    <arg value="status"/>
</exec>
```

If `dir` is omitted, the process typically inherits Ant's working directory. That directory may differ depending on how the build is invoked: an IDE terminal, a CI runner, or a parent script. For reproducible builds, set `dir` explicitly.

### 4.1. dir Does Not Change Ant's basedir

`dir` only changes the working directory of the process launched by `<exec>`. It does not change the `${basedir}` property, nor does it alter how Ant resolves paths in other tasks.

Example:

```xml
<property name="project.root" location="${basedir}"/>

<exec executable="git" dir="${basedir}/frontend" failonerror="true">
    <arg value="status"/>
</exec>

<echo message="Ant basedir remains ${project.root}"/>
```

Git runs in the `frontend` directory, while `project.root` still points to Ant's project root. These two concepts are independent.

### 4.2. Ensuring the Working Directory Exists

If the working directory is created during the build, create it before invoking the process:

```xml
<target name="prepare-tool-dir">
    <mkdir dir="build/tool-work"/>
</target>

<target name="run-tool" depends="prepare-tool-dir">
    <exec executable="java"
          dir="build/tool-work"
          failonerror="true">
        <arg value="-version"/>
    </exec>
</target>
```

The `dir` path must point to a valid, accessible directory. If the directory does not exist or the process lacks access permissions, Ant may fail to launch the command.

## 5. Setting Environment Variables with env

The nested `<env>` element passes environment variables to the child process. Example:

```xml
<exec executable="java"
      dir="${basedir}"
      failonerror="true">
    <env key="APP_ENV" value="production"/>
    <env key="APP_HOME" value="${basedir}"/>
    <arg value="-jar"/>
    <arg file="dist/app.jar"/>
</exec>
```

Inside the Java process, those variables can be read via:

```java
String environment = System.getenv("APP_ENV");
String appHome = System.getenv("APP_HOME");
```

Commonly used attributes of `<env>`:

| Attribute | Meaning |
|---|---|
| `key` | Environment variable name |
| `value` | String value |
| `path` | Path value, converted to the operating system's separator |
| `file` | Value taken from a file path |

Typically, use `key` together with one of `value`, `path`, or `file`. `path` is useful for variables like `PATH`, `CLASSPATH`, or variables holding a directory list according to platform conventions.

Example setting a variable containing a path:

```xml
<exec executable="java" dir="${basedir}" failonerror="true">
    <env key="APP_CONFIG_DIR" path="${basedir}/config"/>
    <arg value="-jar"/>
    <arg file="dist/app.jar"/>
</exec>
```

A `path` value is converted by Ant according to the operating system's path-separator rules. If the program needs an ordinary path string rather than a path list, use `value`.

## 6. Environment Inheritance and newenvironment

By default, the child process inherits the environment from the Ant process, and variables declared in `<env>` are then added or replaced by matching name.

```xml
<exec executable="java" dir="${basedir}" failonerror="true">
    <env key="APP_ENV" value="test"/>
    <arg value="-version"/>
</exec>
```

If a completely fresh environment is needed, you can set `newenvironment="true"`:

```xml
<exec executable="java"
      dir="${basedir}"
      newenvironment="true"
      failonerror="true">
    <env key="APP_ENV" value="test"/>
    <env key="APP_HOME" value="${basedir}"/>
    <arg value="-version"/>
</exec>
```

With `newenvironment="true"`, the process receives only the environment variables declared for the task. Potentially required system variables such as `PATH`, `SystemRoot`, `TEMP`, `HOME`, or runtime-locating variables may no longer be available unless re-declared.

Therefore, only enable `newenvironment="true"` when you genuinely want to isolate the environment and have identified every required variable. For most regular builds, keeping the default to inherit the environment and overriding specific needed variables is simpler.

## 7. Reading Existing Environment Variables into Ant Properties

If you need to read current environment values in the build file, you can use `<property environment="..."/>`:

```xml
<property environment="env"/>

<target name="show-environment">
    <echo message="PATH = ${env.PATH}"/>
    <echo message="JAVA_HOME = ${env.JAVA_HOME}"/>
</target>
```

Ant maps environment variables into properties with the specified prefix. In the example, `PATH` becomes `${env.PATH}`, and `JAVA_HOME` becomes `${env.JAVA_HOME}`.

You can use these properties to configure executables or pass them along to child processes:

```xml
<property environment="env"/>

<target name="show-java-home">
    <echo message="JAVA_HOME=${env.JAVA_HOME}"/>
    <exec executable="java" dir="${basedir}" failonerror="true">
        <arg value="-version"/>
    </exec>
</target>
```

The example above invokes `java` via `PATH`; if you want to call the executable inside `JAVA_HOME`, append the platform-specific filename, such as `bin/java` on Unix-like systems or `bin/java.exe` on Windows.

Note that environment variable casing may vary across operating systems. Ant properties are case-sensitive, so use the exact name provided by the environment. If `JAVA_HOME` is not set, referencing `${env.JAVA_HOME}` may be unset; check beforehand before using it.

## 8. Restricting Commands by Operating System with the os Attribute

The `<exec>` task has an `os` attribute to specify a comma-separated list of operating system names allowed to run the command.

```xml
<exec executable="tools/windows-tool.exe"
      os="Windows 10,Windows 11"
      dir="${basedir}"
      failonerror="true">
    <arg value="--check"/>
</exec>
```

If the current operating system does not match the `os` list, the task skips running the command. `os` is suitable when only a single command needs to be restricted by OS name.

However, specific OS names can vary across Windows or JDK versions. For example, `os.name` on a Windows machine may be reported by the JVM as `Windows 10` even on some newer Windows versions. Therefore, if the goal is distinguishing OS families, checking by `family` is usually more durable.

## 9. Using the os Condition to Create Per-Platform Targets

Ant has the `<os>` condition to check the operating system by `family`, `name`, or `architecture`. You can use `<condition>` to set properties and then control targets via `if`/`unless`.

```xml
<condition property="os.windows">
    <os family="windows"/>
</condition>

<condition property="os.unix">
    <os family="unix"/>
</condition>

```

Then define the corresponding targets:

```xml
<target name="run-windows-tool" if="os.windows">
    <exec executable="cmd.exe" dir="${basedir}" failonerror="true">
        <arg value="/c"/>
        <arg file="tools/run-windows.cmd"/>
        <arg value="--mode"/>
        <arg value="build"/>
    </exec>
</target>

<target name="run-unix-tool" if="os.unix">
    <exec executable="/bin/sh" dir="${basedir}" failonerror="true">
        <arg file="tools/run-unix.sh"/>
        <arg value="--mode"/>
        <arg value="build"/>
    </exec>
</target>

<target name="run-platform-tool"
        depends="run-windows,run-unix"/>
```

Each target has its own condition. A target not matching the current operating system is skipped; the matching target executes its corresponding command.

A target's `if` condition checks whether the property exists. In the example, `<condition>` only sets `os.windows` or `os.unix` when the family matches, so the corresponding target is enabled according to the operating system.

## 10. Validating the Operating System and Failing If Unsupported

If the build only supports certain platforms, do not let all targets be skipped and finish as a success. You can create a combined property and stop with `<fail>` when the operating system is not in the supported list.

```xml
<condition property="os.windows">
    <os family="windows"/>
</condition>

<condition property="os.unix">
    <os family="unix"/>
</condition>

<condition property="os.supported">
    <or>
        <isset property="os.windows"/>
        <isset property="os.unix"/>
    </or>
</condition>

<target name="validate-platform">
    <fail unless="os.supported"
          message="This build supports Windows and Unix-like operating systems only."/>
</target>
```

Make platform targets depend on `validate-platform` if subsequent steps are only valid on supported operating systems.

If CPU architecture also needs to be checked, the `<os>` condition can use `arch`, such as `arch="amd64"` or `arch="aarch64"`. Architecture values are strings reported by the JVM and may vary across JDK vendors; verify them in the actual CI environment.

## 11. Combining executable, dir, env, and OS Conditions

The following example selects a script by platform, sets the working directory, and provides runtime configuration:

```xml
<project name="external-tool-demo" default="run-tool" basedir=".">
    <property name="work.dir" location="${basedir}/build/tool-work"/>
    <property name="tool.mode" value="verify"/>

    <condition property="os.windows">
        <os family="windows"/>
    </condition>
    <condition property="os.unix">
        <os family="unix"/>
    </condition>

    <target name="prepare">
        <mkdir dir="${work.dir}"/>
    </target>

    <target name="validate-platform" depends="prepare">
        <condition property="os.supported">
            <or>
                <isset property="os.windows"/>
                <isset property="os.unix"/>
            </or>
        </condition>
        <fail unless="os.supported"
              message="No external-tool script is configured for this operating system."/>
    </target>

    <target name="run-windows" depends="validate-platform" if="os.windows">
        <exec executable="cmd.exe"
              dir="${work.dir}"
              failonerror="true"
              timeout="120000">
            <env key="APP_ENV" value="ci"/>
            <env key="APP_MODE" value="${tool.mode}"/>
            <arg value="/c"/>
            <arg file="${basedir}/tools/run-windows.cmd"/>
            <arg value="--input"/>
            <arg file="${basedir}/dist/app.jar"/>
        </exec>
    </target>

    <target name="run-unix" depends="validate-platform" if="os.unix">
        <exec executable="/bin/sh"
              dir="${work.dir}"
              failonerror="true"
              timeout="120000">
            <env key="APP_ENV" value="ci"/>
            <env key="APP_MODE" value="${tool.mode}"/>
            <arg file="${basedir}/tools/run-unix.sh"/>
            <arg value="--input"/>
            <arg file="${basedir}/dist/app.jar"/>
        </exec>
    </target>

    <target name="run-tool" depends="run-windows,run-unix">
        <echo message="External tool completed for ${tool.mode}."/>
    </target>
</project>
```

In the example:

1. `prepare` creates the working directory.
2. `validate-platform` confirms the OS is supported.
3. `run-windows` runs only on Windows and uses `cmd.exe /c` to invoke the `.cmd` file.
4. `run-unix` runs only on Unix-like OSes and invokes the script via `/bin/sh`.
5. Both branches run inside `${work.dir}` and receive `APP_ENV` and `APP_MODE`.
6. `failonerror` and `timeout` protect the build when the command errors or runs too long.

Script paths and artifacts must exist before the target runs. If a script requires execute permission on Unix, you can invoke it via `/bin/sh` as shown or grant the executable permission to the file in the repository.

## 12. Collecting stdout, stderr, and Exit Code

External processes typically write results to stdout and diagnostics to stderr. Ant can display both streams in the log or write them to files/properties.

Example saving output to files:

```xml
<target name="capture-git-status">
    <mkdir dir="build"/>
    <exec executable="git"
      dir="${basedir}"
      output="build/git-status.txt"
      error="build/git-error.txt"
      failonerror="false"
      resultproperty="git.exit.code">
    <arg value="status"/>
    <arg value="--short"/>
</exec>

<echo message="Git exit code: ${git.exit.code}"/>
</target>
```

Related attributes:

- `output`: file receiving stdout.
- `error`: file receiving stderr.
- `outputproperty`: property receiving stdout.
- `errorproperty`: property receiving stderr.
- `resultproperty`: property receiving the process exit code.
- `failonerror`: fails the build if the command returns a non-zero code.
- `timeout`: limits execution time.

If using `failonerror="false"`, check `resultproperty` if a non-zero exit code should still be treated as an error. Ant properties are immutable, so use distinct property names for each command that needs checking within the same invocation.

Example stopping after checking the exit code:

```xml
<exec executable="tools/validator"
      dir="${basedir}"
      failonerror="false"
      resultproperty="validator.exit.code">
    <arg value="dist/app.jar"/>
</exec>

<condition property="validator.succeeded">
    <equals arg1="${validator.exit.code}" arg2="0"/>
</condition>

<fail unless="validator.succeeded"
      message="External validation failed with exit code ${validator.exit.code}."/>
```

Do not rely on stdout content to determine success if the command already provides a clear exit code. The standard process convention is `0` indicating success and a non-zero value indicating failure.

## 13. Shells, Scripts, and Differences Between Operating Systems

The `<exec>` task launches an executable directly; it does not automatically process shell operators like `>`, `|`, `&&`, wildcards, or `$NAME` variables like an interactive shell.

The following example is not a reliable way to redirect output:

```xml
<exec executable="java">
    <arg value="-version"/>
    <arg value="&gt;"/>
    <arg value="version.txt"/>
</exec>
```

Here `>` is passed as an argument to the Java program, not as a shell redirection operator.

If shell syntax is needed, invoke the shell explicitly. On Windows:

```xml
<exec executable="cmd.exe" dir="${basedir}" failonerror="true">
    <arg value="/c"/>
    <arg value="echo build started &gt; build-status.txt"/>
</exec>
```

On Unix-like systems:

```xml
<exec executable="/bin/sh" dir="${basedir}" failonerror="true">
    <arg value="-c"/>
    <arg value="echo build started &gt; build-status.txt"/>
</exec>
```

Only use a shell when shell syntax is genuinely needed. When possible, use Ant's `output`, `error`, and direct `<arg>` elements; that approach is less environment-dependent and avoids complex quoting.

### 13.1. Calling Batch Files on Windows

`.bat` or `.cmd` files need to be run through the command interpreter. Example:

```xml
<exec executable="cmd.exe" dir="${basedir}" failonerror="true">
    <arg value="/c"/>
    <arg file="tools/build-native.cmd"/>
    <arg value="Release"/>
</exec>
```

`/c` tells `cmd.exe` to run the passed command and then exit. Use separate `<arg>` elements to preserve the script's arguments accurately.

### 13.2. Calling Shell Scripts on Unix-like Systems

```xml
<exec executable="/bin/sh" dir="${basedir}" failonerror="true">
    <arg file="tools/build-native.sh"/>
    <arg value="Release"/>
</exec>
```

Invoking via `/bin/sh` does not require the script to have the executable bit set, but the script must be compatible with that shell. If the script requires Bash, invoke `/bin/bash` rather than assuming `/bin/sh` supports all Bash syntax.

## 14. PATH and How Executables Are Found

When `executable` is just a command name like `git`, Ant and the operating system must locate the program in the execution environment. If CI does not have the same `PATH` as a personal machine, the command may not be found.

You can inspect the environment:

```xml
<property environment="env"/>

<target name="show-path">
    <echo message="PATH=${env.PATH}"/>
    <echo message="JAVA_HOME=${env.JAVA_HOME}"/>
</target>
```

Some Ant versions/configurations provide the `resolveexecutable` and `searchpath` attributes to control resolving relative executables or searching executables on `PATH`. When using them, read the documentation for your project's Ant version and test the behavior in CI.

For critical release tools, the most predictable approach is usually providing an explicitly configured path or verifying beforehand that the executable exists. Do not hard-code personal paths such as `C:/Users/...` into shared build files.

## 15. Checking the Executable Before Invoking

You can use `<available>` to check for an executable file at a known path:

```xml
<property name="tool.path" location="${basedir}/tools/release-checker.exe"/>

<target name="validate-tool">
    <available file="${tool.path}"
               type="file"
               property="tool.exists"/>
    <fail unless="tool.exists"
          message="Required tool was not found at ${tool.path}."/>
</target>

<target name="run-checker" depends="validate-tool">
    <exec executable="${tool.path}" dir="${basedir}" failonerror="true">
        <arg value="--check"/>
    </exec>
</target>
```

Checking the file only works when the executable's location is known. If the executable is found from `PATH`, another check appropriate to the OS is needed, or run a version/health-check command and check the exit code.

## 16. Important exec Attributes for Operations

| Attribute | Purpose | When to Use |
|---|---|---|
| `executable` | Program to run | Always required |
| `dir` | Child process working directory | When the command uses relative paths or must run in a specific module |
| `os` | List of permitted OS names | When a command is only valid on certain OS names |
| `failonerror` | Fail build on non-zero exit code | When the command is a mandatory step |
| `resultproperty` | Store exit code | When you need to classify or handle the result after the command |
| `output` / `error` | Save stdout/stderr to file | When logs are needed for diagnostics or as artifacts |
| `outputproperty` / `errorproperty` | Store output in property | When output is small and needed in build logic |
| `timeout` | Limit execution time | When a command might hang or wait on external resources |
| `newenvironment` | Do not inherit parent environment | When an isolated environment is needed and all variables are declared |
| `spawn` | Launch without waiting for process completion | Only for background processes whose result is not needed in the build |

With `spawn="true"`, Ant does not wait for the process to finish in the normal way; hence it is unsuitable for build steps requiring an exit code, output, or confirmation of completion before the target continues. Do not use `spawn` for compilers, test runners, validators, or publish steps where results must be verified.

## 17. Security When Passing Environments and Arguments

Environment variables are often used to pass endpoints, profiles, working directories, or secrets to child processes. Avoid writing sensitive values to logs:

- Do not print the entire environment to the terminal or reports.
- Do not hard-code passwords, tokens, or private keys in `build.xml`.
- Use a secret store or CI security mechanism to supply values.
- Only pass variables the command actually needs.
- Avoid using `newenvironment="true"` unless you know all required system variables.
- Avoid putting secrets into `<arg>` if tools might log command lines or process lists.

Some operating systems allow other users on the same machine to inspect process command lines. If a CLI supports reading secrets from environment variables, restricted temporary files, or a secret manager, prefer the method matching your project's security policy.

## 18. Common Errors and Troubleshooting

| Symptom | Common Cause | Resolution |
|---|---|---|
| `Execute failed: ... Cannot run program` | Executable does not exist or is not found in `PATH` | Check `executable`, `PATH`, and execute permissions |
| Command reads the wrong config file | Incorrect working directory | Set `dir` explicitly and check relative paths |
| Script cannot find input | Script assumes cwd is another directory | Pass absolute paths or configure `dir` |
| Environment variable missing in process | `<env>` not declared or wrong variable name | Check `key`, `value`, variable name, and `newenvironment` |
| Command loses `PATH`/`JAVA_HOME` | `newenvironment="true"` used without re-declaring them | Inherit the environment or add all required variables |
| Command runs on the wrong OS | Missing `os` or target condition | Use `os` or `<condition><os .../></condition>` |
| Target succeeds even though command returned an error | `failonerror="false"` and `resultproperty` not checked | Enable `failonerror` or check exit code then `<fail>` |
| Build hangs running external tool | Process waits indefinitely or waits for input | Set `timeout`, supply input, or run command in non-interactive mode |
| `>` symbol does not create a file | Ant passes it as an ordinary argument | Use `output` or invoke a shell explicitly |
| Argument with spaces gets split | Command concatenated incorrectly with `line` string | Use one `<arg value>` or `<arg file>` per argument |

## 19. Practice Exercises

1. Write a target that invokes `java -version` using `<exec>`.
2. Add `dir` so the command runs in a subdirectory and have the program print the current working directory.
3. Pass `APP_ENV=development` using `<env>` and read it via `System.getenv()` in a Java program.
4. Set `newenvironment="true"`, run again, and observe which environment variables are no longer inherited; then re-declare the required variables.
5. Use `<property environment="env"/>` to print `JAVA_HOME` and `PATH`.
6. Create two scripts: `run-windows.cmd` and `run-unix.sh`; use `<os family="windows"/>` and `<os family="unix"/>` to select the target.
7. Test the `os` attribute directly on `<exec>` and observe the command being skipped on a non-matching OS.
8. Call a program returning a non-zero exit code; compare `failonerror="true"` with `failonerror="false" resultproperty="..."`.
9. Configure `output` and `error` to store stdout/stderr separately.
10. Set a short `timeout` for a long-running command and observe how Ant handles the timeout.

After the exercises, learners should be able to explain how `executable` differs from `dir`, why Ant's environment does not automatically become properties unless declared, how `newenvironment` affects the child process, and how to restrict commands by operating system.

## 20. Principles for Using exec in Production Builds

Specify `executable` clearly, set the working directory intentionally, pass arguments via individual `<arg>` elements, and declare the exact environment variables the program needs. Use `os` for simple commands that run only on specific OS names; use `<os>` conditions and separate targets when each platform requires a different executable or script.

For mandatory commands, set `failonerror="true"` or check the exit code and stop with `<fail>`. Collect stdout/stderr when diagnostics are needed, set `timeout` for commands at risk of hanging, and avoid writing secrets to logs. These rules turn external processes into build steps that are reproducible, controllable, and stable across developer machines and CI.

## 21. References

- [Apache Ant Manual: Exec Task](https://ant.apache.org/manual/Tasks/exec.html)
- [Apache Ant Manual: Conditions – OS Condition](https://ant.apache.org/manual/Conditions.html)
- [Apache Ant Manual: Property Task](https://ant.apache.org/manual/Tasks/property.html)
