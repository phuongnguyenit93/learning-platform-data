# Running the Same Buildfile Across Multiple Operating Systems to Detect Implicit Dependencies in Apache Ant

Apache Ant is designed to describe build workflows in XML and execute them through Java. As a result, a single `build.xml` can run across Windows, Linux, and macOS. However, **a buildfile succeeding on one machine does not guarantee the build process is OS-independent**. A build can inadvertently rely on mismatched path casing, Windows-only path separators, shell commands available only on Linux, a developer's local environment variables, or OS-specific encoding and execute-permission behavior.

Running **the exact same buildfile** across different operating systems is an empirical way to surface these implicit dependencies. This guide explains how to set up a fair cross-platform test, classify failures by root cause, adapt Ant for portability, and integrate the test into CI.

## 1. What Do "Same Buildfile" and "Implicit Dependency" Mean?

A **buildfile** is the XML document Ant reads, typically named `build.xml`. Inside it, `<project>` defines `<target>` elements, and each target executes tasks such as `<javac>`, `<copy>`, `<jar>`, or `<exec>`.

Example:

```xml
<project name="example" default="package" basedir=".">
    <target name="prepare">
        <mkdir dir="build/classes"/>
    </target>

    <target name="compile" depends="prepare">
        <javac srcdir="src/main/java"
               destdir="build/classes"
               encoding="UTF-8"
               includeantruntime="false"/>
    </target>

    <target name="package" depends="compile">
        <jar destfile="build/app.jar" basedir="build/classes"/>
    </target>
</project>
```

When a repository has matching Java sources, you can invoke **the same targets** across operating systems:

```bash
ant -f build.xml clean package
```

Note: the XML snippet above does not declare a `clean` target yet, so for that standalone sample the valid command is `ant -f build.xml package`. When running `clean package` in the practice examples below, we will add the `clean` target explicitly.

An **implicit dependency** is a condition the build requires to succeed that has not been adequately documented, verified, or standardized. For example:

- Ant finds `bash` because Git Bash is installed on a personal laptop, while the Windows CI runner lacks `bash` on `PATH`.
- A path in `build.xml` says `Config/app.properties` while the real file is `config/app.properties`; a case-insensitive filesystem hides the bug.
- A task invokes `python3` even though a developer machine uses `python`, or vice versa.
- Sources are saved in UTF-8, yet compilation falls back to another default platform encoding.
- A script runs assuming a specific working directory that is never declared in the build.

Cross-platform testing exposes these assumptions because each OS, shell, and filesystem behaves differently.

## 2. Distinguishing the Dependency Layers to Observe

A failure that differs across Windows, Linux, and macOS is not necessarily caused by Ant itself. Before fixing anything, distinguish the layers:

| Dependency Layer | Potential Differences | Typical Symptoms |
| --- | --- | --- |
| Filesystem | Case sensitivity, path syntax, symlinks, permissions | `File not found`, missing files, copy errors |
| Shell and external commands | `cmd.exe`, PowerShell, `sh`, `bash`, `cp`, `rm` | Executable not found, non-zero exit code |
| JDK/JRE | Java version, `JAVA_HOME`, compiler, locale | `javac` errors, incompatible class versions |
| Apache Ant and extension tasks | Ant version, task libraries, Ant installation | `taskdef` errors, unsupported attributes/tasks |
| Environment variables and working dir | `PATH`, `HOME`, `TEMP`, working directory | Build succeeds only on one machine |
| Encoding and line endings | UTF-8, CRLF/LF, default charset | Garbled characters, broken scripts, failed string comparisons |
| Permissions and system tools | Execute bit, file locks, antivirus | `Permission denied`, unable to delete/write files |
| File ordering, timestamps, and timezone | Directory listing order, ZIP/JAR timestamps, timezone | Inconsistent artifacts or tests |

The objective is finding **reproducible platform-level causes**, not merely comparing differing log lines.

## 3. Setting Up a Fair Comparison Test

If each machine checks out a different source revision and runs a different Java version, it becomes hard to tell whether a failure stems from the OS or environment drift. Establish a common baseline:

1. **Use the exact same repository commit.** Check out the same revision, including `build.xml`, imported files, versioned libraries, and scripts.
2. **Standardize Java and Ant versions.** Use the same JDK (e.g., JDK 17) and supported Ant version everywhere. If testing version compatibility too, make that a separate test axis.
3. **Run the exact same targets.** Execute identical Ant commands and `-D` parameters across machines—typically starting from `clean` through an aggregate target like `verify` or `dist`.
4. **Control inputs.** Verify dependencies are committed, downloaded, or generated by an explicit preparation target; never rely on leftover files from prior builds.
5. **Record environment details.** Buildfile path, Java/Ant versions, OS, execution directory, and required configuration variables.
6. **Compare outputs sensibly.** Verify generated artifacts, expected file counts, and tests; do not expect every ZIP/JAR to match byte-for-byte unless timestamps, entry ordering, and metadata are explicitly normalized.

Common inspection commands:

```bash
java -version
ant -version
ant -f build.xml -projecthelp
```

`ant -f build.xml -projecthelp` prints project info and targets that carry a `description`; it **does not necessarily list every target** if some lack `description`. When tracing a failure, add `-verbose` or `-debug` to the failing command itself.

Record the commit under test:

```bash
git rev-parse HEAD
```

Testing should cover both **clean builds** and **incremental builds**. Clean builds uncover missing inputs or accidental reliance on leftover outputs; incremental builds reveal timestamp comparison issues or file locks held by other processes.

## 4. Creating a Baseline Cross-Platform Test Buildfile

Start with a small buildfile free of shell dependencies. Assume a project containing `src/main/java` and `src/main/resources` that produces a JAR:

```text
demo/
├── build.xml
└── src/
    └── main/
        ├── java/
        │   └── demo/
        │       └── Main.java
        └── resources/
            └── app.properties
```

`build.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="portable-demo" default="verify" basedir=".">
    <property name="source.dir" location="src/main/java"/>
    <property name="resources.dir" location="src/main/resources"/>
    <property name="output.dir" location="build"/>
    <property name="classes.dir" location="${output.dir}/classes"/>
    <property name="jar.file" location="${output.dir}/demo.jar"/>

    <target name="environment">
        <echo message="OS: ${os.name}"/>
        <echo message="Java: ${java.version}"/>
        <echo message="Ant: ${ant.version}"/>
        <echo message="Base directory: ${basedir}"/>
        <available file="${source.dir}" type="dir"
                   property="source.exists"/>
        <fail unless="source.exists"
              message="Missing source directory: ${source.dir}"/>
    </target>

    <target name="clean">
        <delete dir="${output.dir}"/>
    </target>

    <target name="prepare" depends="environment">
        <mkdir dir="${classes.dir}"/>
    </target>

    <target name="compile" depends="prepare">
        <javac srcdir="${source.dir}"
               destdir="${classes.dir}"
               encoding="UTF-8"
               includeantruntime="false"/>
    </target>

    <target name="copy-resources" depends="prepare">
        <copy todir="${classes.dir}">
            <fileset dir="${resources.dir}"
                     includes="**/*"/>
        </copy>
    </target>

    <target name="package" depends="compile,copy-resources">
        <jar destfile="${jar.file}"
             basedir="${classes.dir}"/>
    </target>

    <target name="verify" depends="package">
        <available file="${jar.file}" type="file"
                   property="artifact.exists"/>
        <fail unless="artifact.exists"
              message="Package task did not create the JAR"/>
        <echo message="Created ${jar.file}"/>
    </target>
</project>
```

In this project, `src/main/resources` must exist per the layout shown. The `environment` target prints diagnostics and confirms the source root exists. `clean`, `mkdir`, `javac`, `copy`, and `jar` rely on Ant tasks rather than OS-specific directory deletion/creation commands.

Run from the `demo` directory on any OS with Java and Ant installed:

```bash
ant -f build.xml clean verify
```

On the CLI, `ant -f build.xml clean verify` executes the passed targets in sequence, resolving `verify`'s `depends` graph as usual. In production builds, ensure `clean` never deletes outside the `build` area; always declare output paths explicitly.

## 5. Path and Case-Sensitivity Bugs

### 5.1. Do Not Hardcode One OS's Separator

Error-prone setup:

```xml
<property name="classes.dir" value="build\classes"/>
<property name="source.file" value="src\main\java\demo\Main.java"/>
```

Backslashes (`\`) belong to Windows path syntax; on other systems, those strings may fail to resolve directories as intended. Better practice is using `/` in relative XML paths together with `location` for file-path properties:

```xml
<property name="classes.dir" location="build/classes"/>
<property name="source.dir" location="src/main/java"/>
```

Ant/Java translates paths into the representation suited to the host OS. When configuring classpaths, use `<path>` instead of joining manually with `;` or `:`:

```xml
<path id="compile.classpath">
    <pathelement location="build/classes"/>
    <fileset dir="lib" includes="*.jar"/>
</path>

<javac srcdir="src/main/java"
       destdir="build/classes"
       includeantruntime="false">
    <classpath refid="compile.classpath"/>
</javac>
```

On Windows, classpath entries are joined with the Windows separator; on Unix-like systems, the Unix separator is used. A hardcoded string such as `lib/a.jar;lib/b.jar` introduces an implicit OS-format dependency wherever Ant does not automatically convert it.

### 5.2. Filesystem Case Sensitivity

Suppose the real file is `src/main/resources/config/app.properties`, while Ant references:

```xml
<copy file="src/main/resources/Config/app.properties"
      tofile="build/app.properties"/>
```

A case-insensitive filesystem accepts `Config` in place of `config`. Linux commonly uses case-sensitive filesystems, whereas Windows commonly does not; macOS depends on volume formatting. Therefore, **never assume all Windows or macOS machines share identical properties**, nor infer case-sensitivity guarantees solely from OS names.

Fix paths in the buildfile to match the exact names stored in version control—covering directories, JAR names, classes/packages, and resources. Never "fix" this by committing two files differing only in case, as that breaks checkouts on case-insensitive filesystems.

### 5.3. Absolute Paths and Working Directories

Paths such as `C:\Users\...\project` or `/home/alice/project` tie the build to one workstation. Replace them with paths relative to `basedir`, or let operators pass overrides:

```xml
<project name="demo" default="show-path" basedir=".">
    <property name="source.dir" location="src/main/java"/>
    <target name="show-path">
        <echo message="Source: ${source.dir}"/>
    </target>
</project>
```

If an external script requires a specific working directory, set `dir` on `<exec>` instead of assuming the user ran `cd` beforehand:

```xml
<exec executable="git" dir="${basedir}" failonerror="true">
    <arg value="status"/>
    <arg value="--short"/>
</exec>
```

This still requires `git` on `PATH`, yet eliminates uncontrolled dependence on the terminal's working directory.

## 6. Shell Commands and Executables as Common Implicit Dependencies

Snippets like the following may only work on a subset of machines:

```xml
<exec executable="rm">
    <arg value="-rf"/>
    <arg value="build"/>
</exec>

<exec executable="bash">
    <arg value="-c"/>
    <arg value="./scripts/package.sh"/>
</exec>
```

Windows normally lacks native `rm` and `bash` commands. Conversely, `cmd /c`, `copy`, and `del` are not standard shell interfaces on Linux/macOS. Installing Git Bash or WSL locally can mask these dependencies.

Whenever Ant supports an operation natively, prefer built-in tasks:

| Goal | Shell-Dependent Approach | Equivalent Ant Task |
| --- | --- | --- |
| Create directories | `mkdir -p build/classes` | `<mkdir dir="build/classes"/>` |
| Delete build tree | `rm -rf build` | `<delete dir="build"/>` |
| Copy files/sets | `cp -r ...` | `<copy>` with `<fileset>` |
| Create archives | shell `zip`, `jar` | `<zip>`, `<jar>` |
| Compile Java | shell `javac` | `<javac>` |
| Run Java class | shell `java` | `<java>` |

If an external tool (such as a code generator, formatter, or alternate compiler) is still required, parameterize the executable as a property so callers or CI can supply the right value:

```xml
<project name="external-tool" default="check">
    <property name="tool.executable" value="my-tool"/>

    <target name="check">
        <exec executable="${tool.executable}" failonerror="true">
            <arg value="--version"/>
        </exec>
    </target>
</project>
```

On each environment, pass the matching executable path if needed:

```bash
ant -f build.xml -Dtool.executable=my-tool check
```

`-D` allows configuration without editing `build.xml`. On Windows, an executable may carry a `.cmd`/`.bat` extension; on Unix-like systems, it may be a binary or an executable script. Inside `<exec>`, use `<arg value="..."/>` elements for individual arguments instead of concatenating shell command strings containing spaces or special characters.

Never set `failonerror="false"` just to make a cross-platform run turn green: doing so quietly hides external tool failures.

## 7. Environment Variables, Java, and Ant: Verify Before Use

A build can implicitly depend on `JAVA_HOME`, `ANT_HOME`, `PATH`, or local library locations. Ant can read environment variables via:

```xml
<property environment="env"/>
```

Example when a tool is required:

```xml
<project name="tool-required" default="check-tool">
    <property environment="env"/>

    <target name="check-tool">
        <fail unless="env.MY_TOOL_HOME"
              message="Set MY_TOOL_HOME before running this build"/>
        <echo message="External tool directory: ${env.MY_TOOL_HOME}"/>
    </target>
</project>
```

`<fail unless="...">` surfaces the build's assumptions upfront instead of letting downstream tasks fail with cryptic errors. Pay attention to environment-variable casing; operating systems store and look up names differently, while Ant property references are exact.

For Java, record both the active runtime and compiler versions:

```bash
java -version
javac -version
ant -version
```

Machines with multiple JDKs installed may resolve `java` in a terminal differently from the Java installation selected by Ant's launcher. When investigating, check `JAVA_HOME`, `PATH`, and logged environment details. If the build uses external tasks loaded via `<taskdef>`, those dependencies must also be provided consistently across all OSes.

**Separate OS testing from version testing:** keep Java and Ant versions identical across runners at first. Once cross-platform stability is confirmed, add a JDK/Ant version axis if project requirements demand it.

## 8. Encoding, Line Endings, and Script Generation

Java files containing Vietnamese or other Unicode characters may compile on one machine and fail on another if tasks rely on the platform default charset. Specify encoding explicitly:

```xml
<javac srcdir="src/main/java"
       destdir="build/classes"
       encoding="UTF-8"
       includeantruntime="false"/>
```

For text written, filtered, or read by other tasks, check whether those tasks provide `encoding`/`outputencoding` attributes and apply them consistently. Never apply text filtering to binary files just to normalize line endings.

Line endings also differ:

- Windows tools commonly use CRLF (`\r\n`).
- Linux/macOS commonly use LF (`\n`).
- Shell scripts with a shebang such as `#!/bin/sh` fail if accidentally saved with CRLF; the kernel/interpreter can treat `\r` as part of the interpreter path.

When generating LF shell scripts intentionally, Ant offers `<fixcrlf>`, for example:

```xml
<target name="prepare-scripts">
    <mkdir dir="build/scripts"/>
    <fixcrlf srcdir="scripts"
             destdir="build/scripts"
             includes="**/*.sh"
             eol="lf"/>
</target>
```

This example **transforms copies of scripts**, leaving source files untouched. In real repositories, configuring line endings via version control also curbs accidental drift. When running scripts on Unix-like systems, execute permissions (`chmod +x`) and interpreter paths must also be managed; line-ending conversion alone does not make scripts executable.

Tests sensitive to locale and timezone also merit attention: tasks or tests formatting numbers, dates, month names, or sorting strings can depend on machine settings. Whenever consistent formatting is required, configure locale/timezone explicitly on the program or JVM and document it in the build.

## 9. Symlinks, File Locks, and Filesystem Behavior

Symlinks (symbolic links) differ in support and behavior depending on user privileges, filesystems, and checkout tools. If a build assumes `assets/current` is a symlink to another tree, copying or scanning files may behave differently on Windows.

With `<fileset>`, specify explicitly whether to traverse symlinks:

```xml
<fileset dir="src/main/resources"
         includes="**/*"
         followsymlinks="false"/>
```

This prevents traversing symbolic links outside the intended boundary; it also changes which resources are collected if required assets sit behind a link. Do not apply it as a blanket fix without understanding the source layout.

File locking is another prominent difference: on Windows, a file held open by a process may resist deletion; on Unix-like systems, unlinking an open file works differently. If `<delete dir="build"/>` fails after tests or background services run, ensure processes are stopped and file handles closed. Avoid hiding failures by ignoring deletion errors, as stale artifacts mask real bugs.

Also watch path-length limits, OS-reserved filenames, permissions, and external/mounted drives. Running across multiple OSes catches many issues, though it does not guarantee compatibility with every filesystem or security policy on a given OS.

## 10. Running the Same Target Across Three Operating Systems

Once a project has `clean` and `verify` targets, manual verification can start as follows:

| Platform | Command Environment | Common Ant Command |
| --- | --- | --- |
| Windows | PowerShell or Command Prompt | `ant -f build.xml clean verify` |
| Linux | Terminal / shell with Ant on `PATH` | `ant -f build.xml clean verify` |
| macOS | Terminal / shell with Ant on `PATH` | `ant -f build.xml clean verify` |

The test aims to keep **`build.xml` and the invoked targets unchanged**, without requiring installation steps for Java and Ant to look identical across OSes. Install Java and Ant using each runner's standard method; if external dependencies are required, declare and provision them beforehand.

Beyond the clean build, run a second build:

```bash
ant -f build.xml verify
```

This second run tests incremental behavior—revealing whether targets unnecessarily rerun, files remain locked, or tasks behave oddly due to timestamps.

Capture a minimum record for each run:

| Field | Example Entry |
| --- | --- |
| Commit | Identical commit SHA across all three machines |
| OS and filesystem | Windows + NTFS; Linux + ext4; macOS + APFS (as actually used) |
| JDK, Ant | Full version strings |
| Command | `ant -f build.xml clean verify` |
| Status | Pass / fail and failing target |
| Key log lines | First error line, path, and task involved |
| Output | Expected JAR/resources/test reports present |

Do not try to diff logs byte-for-byte: absolute paths, separators, timestamps, and OS strings legitimately vary. Compare behavior and the guarantees the build promises instead.

## 11. Diagnosing an OS-Specific Failure

Suppose a build passes on Windows yet fails on Linux:

```text
BUILD FAILED
.../build.xml:18: Warning: Could not find file
.../src/main/resources/Config/app.properties to copy.
```

Investigation steps:

1. Read the specific task and path in the log rather than stopping at `BUILD FAILED`.
2. Check the real filename in the checkout against the path in `build.xml`, paying close attention to `Config` vs. `config`.
3. Confirm the file is actually committed or supplied to the runner, not sitting untracked on a developer machine.
4. Fix the configuration or source name so they match, or add an explicit preparation step.
5. Rerun the **exact same target** on the failing OS first, then across the remaining OSes.

Another example: Linux passes, while Windows reports an executable cannot be found:

```text
Execute failed: java.io.IOException:
Cannot run program "bash": CreateProcess error=2
```

Here, the immediate cause is an `<exec>` task invoking `bash`. If the script merely copies or deletes files, replace it with built-in Ant tasks. If Bash is genuinely required, declare Bash as a mandatory dependency and provision it on Windows runners; do not label the build shell-independent.

### Increasing Log Verbosity When Needed

```bash
ant -f build.xml -verbose clean verify
```

`-verbose` reveals more details about tasks and resolved paths. If insufficient, `-debug` adds deeper detail, though logs are larger and may expose sensitive environment data if shared externally. Never "fix" an error by rewriting a path for one OS while ignoring the rest; rerun the full cross-platform test after every change.

## 12. Pattern for Handling Unavoidable OS Differences

Occasionally a tool genuinely has different executable names on Windows and Unix-like systems. Branch explicitly using `<condition>` and `<os>`:

```xml
<project name="platform-tools" default="show-tool">
    <condition property="tool.executable" value="tool.cmd">
        <os family="windows"/>
    </condition>
    <property name="tool.executable" value="tool"/>

    <target name="show-tool">
        <echo message="Executable: ${tool.executable}"/>
    </target>
</project>
```

In Ant, normal properties keep the first value assigned. On Windows, `<condition>` sets `tool.executable=tool.cmd`; elsewhere, `<property>` falls back to `tool`. This example only resolves the executable name: to run successfully, the tool must still exist on `PATH` or be given by a valid path.

A sound principle is to **isolate unavoidable OS differences inside one clear configuration block**, keeping the bulk of targets and resource logic unified. Avoid scattering OS conditions across tasks where built-in Ant tasks already provide uniform behavior.

When OS-specific targets are required, you can use `if`/`unless` on targets—keeping in mind that Ant still evaluates `depends` chains while the condition governs only whether that target's body runs. Avoid using target conditions to mask dependency cycles or silently skip mandatory steps.

## 13. Integrating Multi-OS Testing into CI

Manual testing helps during diagnosis, while CI catches implicit dependencies whenever code or buildfiles change. A minimal matrix:

```text
                    Same commit, same build.xml
                              |
               +--------------+--------------+
               |              |              |
            Windows         Linux          macOS
               |              |              |
         JDK + Ant        JDK + Ant       JDK + Ant
               |              |              |
          clean verify    clean verify   clean verify
               |              |              |
               +--------------+--------------+
                              |
                    Compare build outcomes
```

Minimal GitHub Actions example **assuming runners already have `ant` on `PATH`**:

```yaml
name: ant-cross-platform

on:
  push:
  pull_request:

jobs:
  verify:
    strategy:
      fail-fast: false
      matrix:
        os: [ubuntu-latest, windows-latest, macos-latest]
    runs-on: ${{ matrix.os }}
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'
      - name: Show build environment
        run: |
          java -version
          ant -version
      - name: Build using the same buildfile
        run: ant -f build.xml clean verify
```

This illustrates an **OS matrix**. The project must ensure Ant and any required task libraries exist on each runner, ideally pinned via tool provisioning; `setup-java` installs Java only and **does not guarantee Ant is present**. If runners lack Ant, add a consistent Ant installation step before `ant -version` and `ant -f ...`. Adjust target names to match your actual buildfile.

For clearer diagnostics, keep each OS's logs separate and upload logs/artifacts on failure per project CI policy. If only Windows fails, triage paths, encoding, shells, permissions, and file locks before altering shared logic. If every OS fails with the same compile error, the cause is likely in shared source code or dependencies.

For projects supporting multiple JDKs, expand the matrix along two axes (e.g., OS and Java 17/21). Since more combinations increase CI runtime, keep a single JDK initially to isolate cross-platform OS issues.

## 14. Avoid "Fixing" by Moving Implicit Dependencies Elsewhere

Quick workarounds can make one machine pass while creating fragility elsewhere:

| Quick Workaround | Why It Misses the Root Cause | Durable Fix |
| --- | --- | --- |
| Replacing all `/` with `\` | Breaks Unix-like paths | Use `/` and Ant `location`/`path` |
| Installing Bash manually without declaring it | Other CI runners still lack Bash | Use Ant tasks or declare tool dependency explicitly |
| Hardcoding a laptop path | Incompatible with other runners | Use `basedir`, properties, and configurable inputs |
| Ignoring `exec` or `delete` errors | Stale artifacts mask broken builds | Fix root cause and fail loudly when required steps fail |
| Using "close enough" filename casing | Fails on case-sensitive filesystems | Align names across Git, code, and buildfile |
| Running only incremental builds | Can rely on prior build outputs | Add clean builds on fresh checkouts |
| Comparing JARs solely by hash | Timestamps/metadata may vary | Compare semantic contents, or normalize outputs for reproducible builds |

When a tool genuinely supports only one OS, that requirement may be an **accepted dependency**. Document the requirement, runtime constraints, and affected targets clearly; do not claim full cross-platform support if an essential step has no path on other OSes.

## 15. End-to-End Investigation Workflow for an Implicit Dependency

Suppose a commit builds on Windows yet fails on Linux and macOS. Apply this workflow:

1. **Pin versions**: verify commit, Java, Ant, Ant libraries, and command invocation match.
2. **Read contextual logs**: locate the first failing task and its path or executable.
3. **Classify the violated assumption**: filename, separator, shell, env, encoding, permissions, symlink, locale, or missing input.
4. **Create a minimal reproduction**: run only the failing target, or extract the task into a tiny test buildfile to isolate the cause.
5. **Fix the underlying config**: switch to built-in Ant tasks, correct paths/properties, or declare the tool dependency explicitly.
6. **Rerun across the full OS matrix**: fixing one OS can alter outputs on another.
7. **Lock the regression into CI**: keep the same verification command so future regressions are caught early.

For instance, if `package` fails because `src/main/resources/Config/app.properties` is missing on Linux, confirm the actual file is `config/app.properties`, fix the path in `build.xml`, and rerun `ant -f build.xml clean package` on all three operating systems. Once Windows still passes and Linux/macOS pass as well, that discrepancy is resolved within the scope of the test.

## 16. Principles to Maintain

- Compare operating systems using the same source commit, `build.xml`, targets, and tool versions.
- Prefer built-in Ant tasks for file, directory, compilation, and packaging operations.
- Write intentional relative paths, using `location` and `path` to resolve system paths.
- Match filenames and directories strictly against version control; never rely on case-insensitive filesystems.
- Declare external tools, environment variables, encodings, and working directories explicitly.
- Test both clean and incremental builds, and inspect resulting artifacts and test reports.
- Maintain a Windows, Linux, and macOS CI matrix aligned with the platforms your project commits to support.

**The biggest payoff of running the same buildfile across operating systems is not simply seeing `BUILD SUCCESSFUL` three times.** Its greater value is surfacing and eliminating assumptions that previously held true only on one developer's machine—local paths, accidentally installed shell utilities, sloppy filenames, inconsistent Java/Ant setups, or leftover build outputs. Once mandatory preconditions are expressed explicitly in Ant and CI, builds become reproducible, diagnosable, and dependable.
