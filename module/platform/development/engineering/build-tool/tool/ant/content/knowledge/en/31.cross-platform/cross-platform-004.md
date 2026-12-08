# Selecting External Tools by OS and Verifying Before Execution in Apache Ant

A project using **Apache Ant** may run across Windows, Linux, and macOS yet still have to invoke external programs: Git to retrieve a revision, a packager, a code-signing tool, a documentation converter, or a project-provided script. The difficulty is that **executable names, invocation conventions, paths, and pre-installed tools differ across operating systems**.

In the **Cross-Platform** chapter of **Build Tool Ant**, this guide shows how to detect the operating system from the JVM running Ant, select the proper executable, verify tool readiness, and only then invoke it via `<exec>`. A reliable build pipeline needs clear error messages when a platform is unsupported, a tool is missing, cannot start, has the wrong version, or returns a non-zero exit code.

## 1. The Problem: "Picked the Right OS" Does Not Mean It Can Run

Suppose the build needs to run Git to determine the current commit:

```bash
git rev-parse --verify HEAD
```

The business intent is the same, yet environments can differ:

| Environment | Typical Invocation | What Must Be Verified |
| --- | --- | --- |
| Windows | `git.exe`, possibly at `C:\Program Files\Git\cmd\git.exe` | Whether Git is on `PATH` or configured via a specific path; `.exe` launches properly |
| Linux | `git`, usually from a directory on `PATH` | Git is installed, executable, and at a compatible version |
| macOS | `git` | Git is actually functional; not just a stub launcher prompting to install developer tools |
| Container/CI | `git` or a custom path provided by the image | Binary exists in the image with appropriate environment settings and permissions |

An Ant build can fail in several ways:

- A script hardcodes `git.exe`, failing on Linux/macOS.
- A script calls `git`, but Git is not installed in the CI environment.
- A packager is only a `.cmd` file on Windows while `<exec>` tries to run it directly as a native executable.
- The tool exists on disk but fails to launch, or runs and exits with a non-zero status.
- An `<exec>` task is skipped by an `osfamily` filter while downstream tasks assume its output was produced.
- The tool on `PATH` is a different version that lacks flags required by the build.

Therefore, the workflow must follow the sequence: **detect platform → select tool → verify usability → execute → validate results**.

## 2. Detecting the Operating System in Ant

Ant provides the `<os>` condition inside `<condition>`. This is declarative and independent of shell syntax:

```xml
<target name="detect-platform">
    <condition property="platform.windows">
        <os family="windows"/>
    </condition>

    <condition property="platform.unix">
        <os family="unix"/>
    </condition>

    <condition property="platform.macos">
        <os family="mac"/>
    </condition>
</target>
```

Values are evaluated against the operating system metadata reported by the JVM running Ant.

| Condition | Meaning |
| --- | --- |
| `<os family="windows"/>` | Windows editions |
| `<os family="unix"/>` | Unix-like family, including Linux and macOS |
| `<os family="mac"/>` | Apple Macintosh/macOS family |
| `<os name="Linux"/>` | Exact OS name matching JVM `os.name` |
| `<os arch="amd64"/>` | Checks architecture reported by JVM/OS |
| `<os family="unix" arch="aarch64"/>` | True only when both OS family and architecture match |

**Note:** macOS typically satisfies both `family="mac"` and `family="unix"`. Do not write two independent branches assuming they will never both run. When dividing into **Windows and Unix**, the macOS branch falls under Unix and the two branches stay disjoint. If you need to distinguish macOS from other Unix systems, use an exclusion condition:

```xml
<condition property="platform.unix.nonmac">
    <and>
        <os family="unix"/>
        <not>
            <os family="mac"/>
        </not>
    </and>
</condition>
```

This represents "Unix but not macOS," which is **not synonymous with Linux**: BSD and other Unix variants also match. If only Linux is supported, check `<os name="Linux"/>` or an appropriate tested condition explicitly.

### Target `if` Checks Property *Existence*

The following example works as intended because `platform.windows` is only set when the condition holds:

```xml
<condition property="platform.windows">
    <os family="windows"/>
</condition>

<target name="windows-step" if="platform.windows">
    <echo message="Running only on Windows"/>
</target>
```

**Common pitfall:**

```xml
<condition property="platform.windows" value="true" else="false">
    <os family="windows"/>
</condition>

<target name="windows-step" if="platform.windows">
    <!-- This branch still runs on Unix because the property exists,
         even though its value is the string "false". -->
</target>
```

In Ant's classic `if="property-name"` target attribute, the string value `"false"` **does not make the property "unset."** If you need boolean value evaluation, use an appropriate condition or the `if:true` syntax supported in newer Ant versions; in this lesson's examples, setting the property only when the condition is true is straightforward and clear.

### Do Not Silently Skip Unsupported Platforms

If the build requires a tool branch to execute, enforce a supported-platform check:

```xml
<condition property="platform.supported">
    <or>
        <os family="windows"/>
        <os family="unix"/>
    </or>
</condition>
<fail unless="platform.supported"
      message="This build only supports Windows or Unix-like systems."/>
```

Without `<fail>`, an `<exec osfamily="...">` task could be silently skipped on a non-matching OS, causing the pipeline to report a false success.

## 3. Selecting the Executable: Two Common Patterns

### 3.1. Same Program, Different Name or Path

Git is a simple example: the executable is normally `git.exe` on Windows and `git` on Linux/macOS. Ant can pick between them using `<condition>`:

```xml
<condition property="git.executable"
           value="git.exe"
           else="git">
    <os family="windows"/>
</condition>
```

If not already configured, `git.executable` is assigned based on OS. Because Ant properties are normally immutable once set, a CI environment can intentionally supply a custom path:

```bash
ant -Dgit.executable=/opt/tools/git/bin/git show-revision
```

On Windows, the path may contain spaces:

```powershell
ant '-Dgit.executable=C:\Program Files\Git\cmd\git.exe' show-revision
```

Depending on the shell, quoting around `-D` may need adjustment, but the value passed to Ant must be **the executable path itself**, without appending `--version` or other arguments.

Key takeaway: `executable` identifies one program; each argument should be passed via its own `<arg>`.

### 3.2. Each Platform Uses a Different Program or Script

Suppose a project has `scripts/export.cmd` for Windows and `scripts/export.sh` for Unix. Instead of forcing both platforms through one OS's shell syntax, create two separate targets and invoke them with their respective interpreters:

```xml
<target name="export-windows"
        depends="detect-platform"
        if="platform.windows">
    <exec executable="cmd.exe"
          osfamily="windows"
          dir="${basedir}"
          failonerror="true">
        <arg value="/d"/>
        <arg value="/c"/>
        <arg file="scripts/export.cmd"/>
    </exec>
</target>

<target name="export-unix"
        depends="detect-platform"
        if="platform.unix">
    <exec executable="sh"
          osfamily="unix"
          dir="${basedir}"
          failonerror="true">
        <arg file="scripts/export.sh"/>
    </exec>
</target>

<target name="export" depends="export-windows,export-unix"/>
```

This is the **branch-selection pattern**; a complete implementation must verify that the script exists and its interpreter can run before invoking it. The next section covers that verification separately.

On Windows, Ant generally cannot launch `.bat` or `.cmd` files directly via Java's process-spawning API, so `cmd.exe /c` is used. On Unix, calling `sh script.sh` avoids depending on the script's execute bit; if a script uses Bash-specific syntax, invoke `bash` and probe for Bash beforehand rather than assuming `sh` equals Bash.

## 4. Three Levels of Pre-Execution Verification

Picking the right filename is only the first step. Depending on the tool, you can verify across the following layers.

### 4.1. Checking That a Configured File Exists

When given a **specific file path**, `<available>` can check whether it exists:

```xml
<property name="tool.executable"
          location="tools/bin/converter"/>

<available file="${tool.executable}"
           type="file"
           property="tool.file.exists"/>

<fail unless="tool.file.exists"
      message="Missing tool at ${tool.executable}"/>
```

`location` resolves an absolute path for Ant to check, without requiring that path to appear in artifacts. `<available type="file">` verifies existence and file type; it **does not guarantee execute permissions, valid binary format, or compatible version**.

When a program lives on `PATH`, `<available file="..." filepath="...">` can search for a filename across a list of directories:

```xml
<property environment="env"/>
<available file="git"
           filepath="${env.PATH}"
           type="file"
           property="git.found.on.path"/>
```

This works when the environment variable is literally named `PATH` in the current runtime, though some Windows environments use different casing like `Path`, and the Windows file is typically `git.exe`. Moreover, finding a file on `PATH` does not prove the program can run. Therefore, for tools on `PATH`, **running a lightweight probe command** is a more practical and accurate check.

### 4.2. Checking That the Tool Launches and Succeeds

A file may exist on disk yet fail due to missing dynamic libraries, lack of permissions, or an incompatible architecture. For tools supporting `--version`, you can probe:

```xml
<exec executable="${git.executable}"
      dir="${basedir}"
      failifexecutionfails="false"
      failonerror="false"
      resultproperty="git.probe.exit"
      outputproperty="git.probe.stdout"
      errorproperty="git.probe.stderr"
      timeout="10000">
    <arg value="--version"/>
</exec>

<fail unless="git.probe.exit"
      message="Unable to launch Git: ${git.executable}"/>

<condition property="git.probe.nonzero">
    <not>
        <equals arg1="${git.probe.exit}" arg2="0"/>
    </not>
</condition>

<fail if="git.probe.nonzero"
      message="Git --version failed: exit=${git.probe.exit}"/>
```

During the **probe** phase, `failifexecutionfails="false"` lets Ant reach the custom `<fail>` task so it can print a clear message if the process could not be created. Next, check both whether the exit-code property was set and whether it equals `0`. If unset, report that the tool is missing or could not start. If non-zero, treat verification as failed.

However, not every tool supports `--version`. Some tools use `-version`, `/?`, or require a specific probe argument. Choose a **lightweight, side-effect-free command** and define success criteria according to that tool's contract. Do not apply an arbitrary probe flag to every program.

### 4.3. Checking Required Version and Capabilities

`git --version` exiting `0` proves basic execution, not that the tool supports every flag the build needs. If the project requires **Git 2.40 or newer**, or a signing tool with a specific provider, enforce additional checks:

- Parse and compare versions by **numeric components** to avoid lexicographical string bugs such as `"2.9" > "2.40"`.
- Probe a specific side-effect-free capability if version numbers alone are insufficient.
- Verify required modules, plugins, or licenses before generating artifacts.
- For high reproducibility, pin the binary using a managed toolchain or container and document the expected version in CI configuration.

Some `--version` commands write to stderr while still exiting `0`; success conditions must reflect each tool's contract. Never assume every program prints to stdout.

## 5. Complete Example: Select Git by OS, Probe First, Use Afterward

The following `build.xml` uses **Apache Ant 1.7+** with Git. The project resides inside **a Git repository with at least one commit**. The goal is to read the current commit; if the OS is unsupported or no usable Git is available, Ant fails with a clear message.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="portable-git" default="show-revision" basedir=".">

    <!-- 1. Detect OS and pick default binary.
         Allows -Dgit.executable=... override when invoking Ant. -->
    <target name="detect-platform">
        <condition property="platform.windows">
            <os family="windows"/>
        </condition>
        <condition property="platform.unix">
            <os family="unix"/>
        </condition>

        <condition property="platform.supported">
            <or>
                <os family="windows"/>
                <os family="unix"/>
            </or>
        </condition>

        <fail unless="platform.supported"
              message="Only Windows or Unix-like (Linux/macOS) systems are supported."/>

        <condition property="git.executable"
                   value="git.exe"
                   else="git">
            <os family="windows"/>
        </condition>
    </target>

    <!-- 2. Run a low-cost probe command. -->
    <target name="verify-git" depends="detect-platform">
        <exec executable="${git.executable}"
              dir="${basedir}"
              failifexecutionfails="false"
              failonerror="false"
              resultproperty="git.check.exit"
              outputproperty="git.check.stdout"
              errorproperty="git.check.stderr"
              timeout="10000">
            <arg value="--version"/>
        </exec>

        <!-- If the process cannot start, resultproperty
             may remain unset. -->
        <fail unless="git.check.exit"
              message="Git not found or could not be launched.
                       Install Git, update PATH, or pass
                       -Dgit.executable=path_to_git"/>

        <!-- Do not confuse 'property exists' with 'exit code is 0'. -->
        <condition property="git.check.failed">
            <not>
                <equals arg1="${git.check.exit}" arg2="0"/>
            </not>
        </condition>

        <fail if="git.check.failed"
              message="Git did not succeed.
                       Exit=${git.check.exit}; stderr=${git.check.stderr}"/>

        <echo message="Git is ready: ${git.check.stdout}"/>
    </target>

    <!-- 3. Run the actual work command only after verification. -->
    <target name="show-revision" depends="verify-git">
        <exec executable="${git.executable}"
              dir="${basedir}"
              failifexecutionfails="true"
              failonerror="true"
              outputproperty="source.revision"
              timeout="10000">
            <arg value="rev-parse"/>
            <arg value="--verify"/>
            <arg value="HEAD"/>
        </exec>

        <echo message="Source revision: ${source.revision}"/>
    </target>
</project>
```

**Normal run:**

```bash
ant show-revision
```

**Run when Git is in a custom location (Linux/macOS):**

```bash
ant -Dgit.executable=/opt/git/bin/git show-revision
```

**Run when Git path contains spaces (PowerShell):**

```powershell
ant '-Dgit.executable=C:\Program Files\Git\cmd\git.exe' show-revision
```

Execution flow:

```text
ant show-revision
       |
       v
detect-platform
       |-- not Windows/Unix -> FAIL
       |-- Windows -> git.exe (if unconfigured)
       '-- Unix    -> git     (if unconfigured)
       |
       v
verify-git: git --version
       |-- cannot spawn process -> FAIL
       |-- exit code != 0       -> FAIL
       '-- exit code == 0       -> continue
       |
       v
show-revision: git rev-parse --verify HEAD
       |-- returns error        -> FAIL
       '-- succeeds             -> display commit
```

**Why are there two `failonerror` settings?** The probe command uses `false` so you can interpret the exit code with a custom diagnostic message. When running the main command, `true` ensures any failing exit code aborts the build. By default, `<exec>` **does not fail the build just because the process returns a non-zero code** unless `failonerror="true"` is set, so it must be specified explicitly.

**Why set `dir="${basedir}"`?** The working directory affects Git commands and many other tools. Specifying the execution directory avoids relying on the Java/Ant process's accidental current working directory.

**Why use three `<arg value="..."/>` elements?** Each argument enters the process as a separate element. Avoid `<arg line="rev-parse --verify HEAD"/>` whenever dynamic inputs may contain spaces or special characters. For file paths, prefer `<arg file="..."/>` so Ant resolves them properly.

## 6. Example: Selecting Different Scripts and Checking Files Before Execution

When each OS has its own script, you can split execution into conditional targets. The example below expects `scripts/export.cmd` and `scripts/export.sh`.

```xml
<project name="portable-export" default="export" basedir=".">

    <target name="detect-platform">
        <condition property="platform.windows">
            <os family="windows"/>
        </condition>
        <condition property="platform.unix">
            <os family="unix"/>
        </condition>
        <condition property="platform.supported">
            <or>
                <os family="windows"/>
                <os family="unix"/>
            </or>
        </condition>
        <fail unless="platform.supported"
              message="No export script available for this operating system."/>
    </target>

    <target name="export-windows"
            depends="detect-platform"
            if="platform.windows">

        <available file="scripts/export.cmd"
                   type="file"
                   property="export.windows.exists"/>
        <fail unless="export.windows.exists"
              message="Missing scripts/export.cmd"/>

        <!-- cmd.exe is the interpreter for .cmd/.bat scripts. -->
        <exec executable="cmd.exe"
              osfamily="windows"
              dir="${basedir}"
              failonerror="true"
              timeout="120000">
            <arg value="/d"/>
            <arg value="/c"/>
            <arg file="scripts/export.cmd"/>
        </exec>
    </target>

    <target name="export-unix"
            depends="detect-platform"
            if="platform.unix">

        <available file="scripts/export.sh"
                   type="file"
                   property="export.unix.exists"/>
        <fail unless="export.unix.exists"
              message="Missing scripts/export.sh"/>

        <!-- If the script uses Bash-specific syntax, call bash
             and probe bash first rather than assuming sh == bash. -->
        <exec executable="sh"
              osfamily="unix"
              dir="${basedir}"
              failonerror="true"
              timeout="120000">
            <arg file="scripts/export.sh"/>
        </exec>
    </target>

    <target name="export"
            depends="export-windows,export-unix"/>
</project>
```

To test the orchestration, two minimal scripts can simply print a line:

**`scripts/export.cmd`**

```bat
@echo off
echo Export hook on Windows
exit /b 0
```

**`scripts/export.sh`**

```sh
#!/bin/sh
set -eu
printf '%s\n' 'Export hook on Unix'
```

When replacing these with real export scripts, add output verification afterward, for example:

```xml
<available file="dist/export.zip"
           type="file"
           property="export.artifact.exists"/>
<fail unless="export.artifact.exists"
      message="Export succeeded but dist/export.zip is missing"/>
```

This output check must run **after the corresponding export target**, inside a verification target with the proper `depends` chain; do not place it beforehand expecting Ant to re-evaluate the condition later.

Checking only for file existence may still be insufficient if an artifact from a previous run remains on disk. For high-reliability builds, clean stale outputs before running or also verify output size, checksum, or format against the contract.

**Windows shell note:** `cmd.exe /c` must handle paths with spaces and `cmd`'s own quoting rules. `<arg file="..."/>` resolves a path into a single argument, yet whenever arbitrary data is interpolated into scripts or shells, you must check characters significant to the interpreter. For tools that provide a native executable directly, calling them via `<exec>` with separate arguments is simpler and safer.

## 7. Paths, `PATH`, and Runtime Environment

### 7.1. Do Not Assume the Same `PATH`

A tool that works in a developer's terminal may not be on Ant's `PATH` when launched from an IDE, a Windows service, a container, or CI. Ant can read the environment:

```xml
<property environment="env"/>
<echo message="Java OS: ${os.name}"/>
```

When troubleshooting, inspect the `PATH` of the **actual Ant process**; opening a separate terminal and running `git --version` only proves that terminal can find Git. Also check `Path` vs. `PATH` casing on Windows environments.

If you need to customize `PATH` specifically for a child process, `<exec>` supports nested `<env>`:

```xml
<exec executable="git"
      failonerror="true">
    <env key="PATH" path="/opt/tools/bin:/usr/local/bin:/usr/bin"/>
    <arg value="--version"/>
</exec>
```

The snippet above **illustrates a Unix `PATH` only**. On Windows, the separator and variable name may differ; do not copy that configuration across all OSes. Overriding `PATH` also alters binary precedence, so it should be explicitly specified in CI. When you have an absolute path to a pinned tool, configure `executable` directly.

### 7.2. Paths Containing Spaces

**Do not merge the executable and its arguments:**

```xml
<!-- Wrong: this is not a valid executable path. -->
<exec executable="C:\Program Files\Git\cmd\git.exe --version"/>
```

**Keep them separate:**

```xml
<exec executable="C:\Program Files\Git\cmd\git.exe"
      failonerror="true">
    <arg value="--version"/>
</exec>
```

When a file or path is an argument:

```xml
<exec executable="${converter.executable}"
      failonerror="true">
    <arg value="--input"/>
    <arg file="input/My Document.txt"/>
    <arg value="--output"/>
    <arg file="build/converted.txt"/>
</exec>
```

`<arg file="..."/>` is appropriate when the parameter is a file path; Ant converts it to the OS-native path format. Always use `<arg value="..."/>` when the parameter is a flag or logical string that is not a file.

### 7.3. Do Not Rely on Shell Syntax Unnecessarily

Normally, `<exec>` invokes **a single program** with an argument list. It does not interpret shell operators such as `|`, `>`, `&&`, or expand `*.txt` like an interactive shell.

```xml
<!-- Wrong expectation: '>' becomes an argument, not redirection. -->
<exec executable="git">
    <arg value="--version"/>
    <arg value=">"/>
    <arg value="version.txt"/>
</exec>
```

To save stdout, use Ant's standard attribute:

```xml
<exec executable="git"
      output="build/git-version.txt"
      failonerror="true">
    <arg value="--version"/>
</exec>
```

For complex commands that genuinely require a shell, invoke the appropriate interpreter via `cmd.exe /c` or `sh -c` and manage quoting carefully. Never concatenate user-supplied strings directly into shell commands; characters such as `&`, `|`, `>`, quotes, and variable expansion tokens can alter command semantics.

### 7.4. How Ant Resolves Executables

`<exec>` provides several options:

- `resolveexecutable="true"`: attempts to resolve the executable path relative to the project directory and current directory.
- `searchpath="true"`: allows searching the system `PATH` when resolving the executable.
- `vmlauncher="false"`: can cause Ant to use an intermediate shell mechanism on some OSes; do not treat it as a universal fix for "`PATH` issues."
- `osfamily="windows"` or `osfamily="unix"`: restricts where the task runs, but **does not report an error** if the task is skipped due to an OS mismatch.

Do not assume `resolveexecutable="true"` always prefers a binary on `PATH`: its behavior can vary by project directory. If your goal is to run a specific managed toolchain, passing the **absolute path to the approved binary** is much clearer.

On Windows, Java's process launcher does not fully apply shell `PATHEXT` rules to locate `.cmd`/`.bat` files from an extensionless name. Using `git.exe` for native binaries and `cmd.exe /c` for batch scripts keeps behavior explicit.

## 8. Error Handling: Required vs. Optional Tools

Not every tool is mandatory. Git might be required for a release build, whereas a preview-image generator might be an optional step.

| Tool Category | If Missing | Implementation Pattern |
| --- | --- | --- |
| Required to produce valid artifacts | **Fail the build** | Probe, `<fail>` with message, then `<exec failonerror="true">` |
| Optional, does not affect core artifacts | Skip intentionally | Record capability explicitly; log message; do not pretend output exists |
| Supported only on select OSes | Block or disable cleanly with message | Check OS first; use conditional target branches |
| Pinned to a specific version | Wrong version is an error | Check required capability/version |
| Must emit an output file | Exit code alone is insufficient | Check generated artifact and clean stale outputs |

When using target `if`/`unless`, distinguish an **unset** property from a property holding the string `"false"`. When using `<exec>`'s `resultproperty`, distinguish a process that **failed to start** (so the result property may remain unset) from one that ran and returned a **non-zero exit code**.

For critical tasks, avoid `spawn="true"`, because Ant will not wait for completion and cannot inspect result properties as in synchronous execution. If a program might hang, set an appropriate `timeout`; treat a timeout as a failure whenever business logic requires success.

In addition, Ant properties are normally write-once. If multiple `<exec>` tasks share the same `resultproperty` or `outputproperty` name, later calls may fail to overwrite the first value. Use **distinct property names per step**, such as `git.check.exit` and `converter.check.exit`.

## 9. Maintaining Reproducibility and Safety with External Tools

Choosing the right branch makes a build **run** across OSes; it does not by itself guarantee **reproducible** outputs across OSes. Two operating systems can produce byte-different artifacts due to line endings, locales, timezones, file permissions, absolute paths, timestamps, compiler versions, and archive entry ordering.

A toolchain contract might specify:

| Component | Example Specification |
| --- | --- |
| Supported OS | Windows 11 x64, Ubuntu x64, macOS ARM64 (per project) |
| Executable | `git.exe` or `git`; configurable path allowed |
| Version | Minimum/exact tested Git version |
| Probe arguments | `--version`, max 10 seconds |
| Working directory | Project `basedir` |
| Environment | `PATH`, locale, timezone/encoding, required config variables |
| Success | Exit code `0` and output matching contract |
| Failure | Fail build naming the tool and configuration hint |
| Artifact | Filename, path, and post-execution validation |

Practical safeguards:

- **Prefer pure Ant tasks** when available: `<copy>`, `<zip>`, `<checksum>`, etc., avoid reliance on OS-specific executables.
- **Pin toolchains in CI**: specific versions, container images, or pipeline-managed binary paths. Running `--version` is a basic sanity check, not proof of trust for an arbitrary binary on `PATH`.
- **Avoid shell injection**: invoke executables directly with `<arg value>`/`<arg file>`. Only use a shell when necessary and never interpolate untrusted input into command strings.
- **Do not log secrets**: never print tokens or passwords via `<echo>`, command lines, or captured stdout archived as artifacts.
- **Ensure clean outputs**: delete or inspect stale outputs before confirming a command created a fresh file.
- **Never swallow errors**: if an external tool is required for success, never let Ant finish with `BUILD SUCCESSFUL` when that tool actually failed.

## 10. Failure Scenarios and Reading Error Messages

| Symptom | Likely Cause | Next Step |
| --- | --- | --- |
| `Cannot run program "git": CreateProcess error=2` | Windows cannot find the matching binary | Use `git.exe`; inspect Ant's `PATH`; pass an absolute path |
| `No such file or directory` | Wrong executable/path or missing in container/CI | Check container image version, `PATH`, and actual file |
| `Permission denied` | Missing execute bit or blocked by system policy | Check permissions, interpreter, or volume mount flags; do not rely solely on `available` |
| `error=193` on Windows | Attempted to directly execute a script or non-Win32 executable | Use the proper interpreter, such as `cmd.exe /c` for `.cmd` |
| `git --version` returns non-zero | Tool failed on startup, missing dependency, or policy error | Check stderr; run the probe inside Ant's actual environment |
| Build reports success despite script failure | `failonerror` defaults to false, or target was skipped | Set `failonerror="true"` and verify required branches |
| Output comes from a previous build | Output was not cleaned or verified fresh | Clean output first, then validate the artifact |
| macOS mistakenly runs two targets | Both `family="mac"` and `family="unix"` evaluate true | Use an exclusion branch or clear target dependencies |
| Fails in IDE but works in terminal | IDE `PATH`, working directory, JDK, or env differs | Print safe environment diagnostics and specify `dir` explicitly |
| Path with spaces drops or splits arguments | Executable merged with flags, or bad shell quoting | Separate `executable` and use independent `<arg>` elements |

**Layered troubleshooting:** If the probe step produces no output at all, check the OS and target conditions. If the probe runs yet `resultproperty` is unset, check process-creation errors. If the exit code is non-zero, read stderr and argument usage. If the exit code is `0` yet the artifact is missing, inspect program logic and post-build checks.

## 11. Practice Exercises

**Exercise 1 — Selecting Git and Handling a Missing Executable.** Create a minimal repository, use the `build.xml` from Section 5, and run `ant show-revision`. Next, pass `-Dgit.executable=not-a-real-program` and observe Ant stopping during the probe step with a message asking to configure the tool. Restore a valid executable and rerun.

**Exercise 2 — Selecting Scripts by OS.** Create `scripts/export.cmd` and `scripts/export.sh` as in Section 6. On Windows, verify the `cmd.exe` branch runs; on Linux/macOS, verify the `sh` branch runs. Temporarily remove **the script for the platform under test** and observe `<available>` and `<fail>` reporting the specific error. Restore the script to complete the test.

**Exercise 3 — File Existence vs. Runnability.** Point the executable to a path that exists on disk without execute permissions (in an appropriate test environment). Compare the result of `<available type="file">` with the `<exec>` probe step. Explain why the first check alone is insufficient to validate a tool.

**Exercise 4 — Non-Zero Exit Codes.** Create a script that always exits with code `7` and call it using `<exec failonerror="false" resultproperty="demo.exit">` to inspect the exit code. Then switch to `failonerror="true"` in the business step and observe the build halting. Explain the role of `failifexecutionfails` when a process cannot even start.

**Exercise 5 — Preparing Cross-Platform CI.** Build a table of required tools, versions, probe commands, expected `PATH`, and required outputs for Windows, Linux, and macOS. From that table, decide which tools can be replaced by Ant tasks and which must be installed or pinned explicitly.

## References

- Apache Ant — [Exec Task](https://ant.apache.org/manual/Tasks/exec.html): `executable`, `osfamily`, `arg`, `dir`, `resultproperty`, `failonerror`, `failifexecutionfails`, `timeout`, and Windows notes.
- Apache Ant — [Conditions](https://ant.apache.org/manual/Tasks/conditions.html): `<os>` condition, OS families, and logical combinators.
- Apache Ant — [Condition Task](https://ant.apache.org/manual/Tasks/condition.html): setting properties conditionally.
- Apache Ant — [Available Task](https://ant.apache.org/manual/Tasks/available.html): checking files, resources, and `filepath`.
- Apache Ant — [Arg/Command-line Types](https://ant.apache.org/manual/using.html#arg): distinguishing `value`, `file`, and command-line arguments.
- Apache Ant — [Target](https://ant.apache.org/manual/targets.html): dependencies and `if`/`unless` conditions.
- Apache Ant — [Property](https://ant.apache.org/manual/Tasks/property.html): loading environment properties and immutability rules.

**Practical conclusion:** Let Ant detect the OS via `<os>`, choose the executable via a configurable property, and verify existence or run a side-effect-free probe before running the real task. For mandatory tools, use exit codes and artifact checks to halt the build whenever real work fails. This keeps an Ant build intentional on every platform and surfaces actionable errors when things go wrong.
