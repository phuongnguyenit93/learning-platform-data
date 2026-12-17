# `JAVA_HOME`, `PATH`, and JDK Selection as a Case Study

> **Chapter:** Tool Environments
>
> **Module:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Master the command-line environment through shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes. Practice scripting, process control, `PATH` configuration, and Bash vs. PowerShell differences for safe, verifiable automation.

A developer machine has both JDK 17 and JDK 21 installed. Opening a terminal, `java -version` shows one version; `javac -version` shows another. `echo "$JAVA_HOME"` prints a third path. The project runs inside the IDE, yet CI builds fail with *unsupported class file major version*, *invalid target release*, or *Java compiler not found*. Rushing to edit system-wide `PATH` or `JAVA_HOME` from a random tutorial can break other projects that rely on a different JDK.

The root cause is that **multiple distinct mechanisms select Java**. The shell locates the `java`/`javac` executable using `PATH` and its command-lookup rules; `JAVA_HOME` is merely an **environment variable convention** that many tools read to locate Java; Maven, Gradle, IDEs, version managers, and toolchains also have their **own** settings. These mechanisms can legitimately point to different installations—or conflict and make builds irreproducible.

This lesson uses the JDK as a concrete example of managing **tool environments**: tracing the actual executable invoked, separating process environment from persistent configuration, choosing a JDK intentionally for a session or project, keeping `PATH` clean, and verifying **which JDK each tool actually uses**. Examples use **read-only** commands or modify only the **current/child process** environment; they never require editing the Registry, system profile files, shared symlinks, or machine settings you do not own.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish a JDK, Java runtime, the `java` launcher, and the `javac` compiler.
2. Understand a JDK's directory layout and the location of its `bin` directory.
3. Explain why `JAVA_HOME` should point to the **JDK root directory**, not `bin`.
4. Explain why `java -version` does not necessarily reflect `JAVA_HOME`.
5. Distinguish `PATH` lookup from a tool reading `JAVA_HOME`.
6. Identify the actual `java` and `javac` via `command -v`, `type -a`, `where.exe`, and `Get-Command`.
7. Understand `PATH`, `PATHEXT`, symbolic links, shell command caches, and executable shims.
8. Inspect version and architecture using commands appropriate for Java 8 or Java 9+.
9. Trace a `java` path through symlinks/alternatives on Linux.
10. Use `/usr/libexec/java_home` on macOS where available.
11. Inspect Java from CMD and PowerShell on Windows.
12. Distinguish `Process`, `User`, and `Machine` environments on Windows.
13. Select a JDK for a single command or subshell **without modifying persistent configuration**.
14. Avoid duplicating `JAVA_HOME/bin` entries in `PATH` when configuration is sourced multiple times.
15. Understand the role of SDKMAN!, jenv, asdf, mise, and other version managers.
16. Distinguish the JDK of the shell, IDE, Maven, Gradle, daemons, and Java toolchains.
17. Distinguish the Java running a build tool from the JDK used for compilation/testing via toolchains.
18. Diagnose cases where `java` and `javac` resolve to **different installations**.
19. Explain why CI, containers, and services have different `PATH` and `HOME` from an interactive terminal.
20. Avoid losing environment data via `setx PATH` on Windows.
21. Avoid `PATH` hijacking, untrusted shims, and information leaks while debugging.
22. Design a verifiable Java version contract for a development team.

## 2. Mental Model: Three Independent Questions

Before editing any variable, ask **three distinct questions**:

| Question | How to find the answer | What you obtain |
| --- | --- | --- |
| When typing `java`, **which file** runs? | `command -v`, `type -a`, `Get-Command`, `where.exe`, inspect symlinks/shims. | The shell's executable resolution path. |
| Where does `JAVA_HOME` currently point? | `printf '%s\n' "$JAVA_HOME"` or `$env:JAVA_HOME`. | An environment variable—does not by itself prove which executable runs. |
| Which JDK do **Maven/Gradle/IDE** use? | Version output, toolchain/IDE settings, build logs, or live processes. | The JDK governing build, compilation, or execution at each tier. |

**Do not substitute one question for another.** `JAVA_HOME=/opt/jdk-21` is one piece of data; `command -v java` returning `/usr/bin/java` is another. You must check where `/usr/bin/java` points and which value the build tool actually uses.

## 3. Diagram of Java Selection Paths

```mermaid
flowchart TD
    A["Shell / IDE / CI launcher"] --> B{"How is Java selected?"}
    B -->|"Invoke java by name"| C["Command lookup via PATH\n+ alias / function / shim"]
    B -->|"Read JAVA_HOME"| D["JAVA_HOME/bin/java\nif supported by the tool"]
    B -->|"Toolchain / IDE setting"| E["Explicitly configured JDK\nor auto-detection"]
    C --> F["Selected executable or symlink"]
    D --> F
    E --> F
    F --> G["Running Java runtime/launcher"]
    E --> H["JDK used for compile/test\nmay differ from build JVM"]
```

**Conceptual diagram:** Not every Java launcher reads `JAVA_HOME`, and not every build tool uses `JAVA_HOME` in the same way. A program can choose a JDK based on settings, toolchains, plugins, or the launcher's environment.

## 4. What Is a JDK and How Does It Differ from a JRE?

A **JDK (Java Development Kit)** provides the runtime and Java development tools, typically:

- `bin/java`: Java launcher, commonly used to run applications.
- `bin/javac`: Java compiler.
- `bin/jar`, `bin/javadoc`, `bin/javap`: additional tools depending on version/distribution.
- Runtime modules, libraries, configuration, and JDK metadata.

A **JRE (Java Runtime Environment)** traditionally refers to an execution-only environment, which may omit the compiler. In Java 8, many JDKs contained a `jre` subdirectory; from Java 9 onward, modular runtime layout changed, so you should not assume `jdk/jre` always exists as before.

### Takeaway for Build Script Authors

If a task needs compilation, check:

```sh
"$JAVA_HOME/bin/javac" -version
```

not just:

```sh
"$JAVA_HOME/bin/java" -version
```

A Java runtime capable of running programs **does not prove** the JDK compiler is present.

## 5. Which Directory Should `JAVA_HOME` Point To?

Linux example:

```text
/opt/jdks/jdk-21/
├── bin/
│   ├── java
│   └── javac
├── conf/
└── lib/
```

A valid value:

```text
JAVA_HOME=/opt/jdks/jdk-21
```

Not:

```text
JAVA_HOME=/opt/jdks/jdk-21/bin
```

Because tools follow the convention:

```text
$JAVA_HOME/bin/java
$JAVA_HOME/bin/javac
```

If `JAVA_HOME` points to `bin`, tools can mistakenly look for paths like:

```text
/opt/jdks/jdk-21/bin/bin/java
```

### On macOS

An example JDK bundle layout looks like:

```text
/Library/Java/JavaVirtualMachines/example-21.jdk/Contents/Home
```

The standard `JAVA_HOME` value is **`Contents/Home`**, not the `.jdk` bundle root and not `Contents/Home/bin`.

### On Windows

Example JDK root:

```text
C:\Program Files\ExampleJDK\jdk-21
```

The Java command inside it is typically at:

```text
C:\Program Files\ExampleJDK\jdk-21\bin\java.exe
```

These paths are examples only: use the actual path of an **installed and trusted JDK** on your machine.

## 6. `JAVA_HOME` Is a Convention, Not a System-Wide JDK Switch

A POSIX shell might set:

```sh
JAVA_HOME=/opt/jdks/jdk-21
export JAVA_HOME
```

Yet when you type:

```sh
java -version
```

the shell typically locates the `java` executable via **`PATH` and command lookup**, without automatically knowing it should run `"$JAVA_HOME/bin/java"`.

If `PATH` is:

```text
/usr/local/bin:/usr/bin:/opt/jdks/jdk-21/bin
```

then the first matching executable in the search order may be a Java installed elsewhere.

### Conversely

If you run:

```sh
"$JAVA_HOME/bin/java" -version
```

you invoke **the launcher in the specified JDK directly**, without relying on `PATH` to resolve the short name `java`. Check that the file exists, has execute permissions, and `JAVA_HOME` is non-empty before invoking it in critical scripts.

## 7. What Role Does `PATH` Play in Java Selection?

On Unix-like systems, `PATH` is a list of directories typically separated by `:`:

```text
/usr/local/bin:/usr/bin:/bin:/opt/jdks/jdk-21/bin
```

On Windows, `PATH` is typically separated by `;`:

```text
C:\Windows\System32;C:\Tools;C:\Program Files\ExampleJDK\jdk-21\bin
```

When a user enters `java`, the shell or process creation API applies appropriate command-lookup rules, typically searching `PATH`. **Order matters greatly.**

### Three Consequences

1. A JDK whose `bin` **appears earlier** may be selected ahead of another JDK.
2. Changing `JAVA_HOME` without changing `PATH` **may not alter** the output of `java -version`.
3. Changing `PATH` without changing `JAVA_HOME` can cause `java` and a build tool to use **two different JDKs**.

`PATH` describes command search order, not a database verifying JDK version, vendor, or trustworthiness.

## 8. The Name `java` Can Be an Executable, Symlink, Shim, or Wrapper

When you type:

```sh
java -version
```

the shell may find:

- A direct executable inside a JDK's `bin` directory.
- A symlink like `/usr/bin/java` pointing through an alternatives manager.
- A shim from SDKMAN!, jenv, asdf, mise, or another tool.
- A shell function or alias named `java`.
- A wrapper script adjusting the environment before invoking real Java.

Therefore, **the first path found is not necessarily the real JDK home**.

### Do Not Delete Shims or Symlinks Before Understanding Them

A package manager's symlink may be part of the system's standard Java selection mechanism. Manually replacing or deleting it can break multiple programs. Check where it points first.

## 9. Reading `JAVA_HOME` Safely in a POSIX Shell

In Bash/Zsh/`sh`:

```sh
printf 'JAVA_HOME=%s\n' "${JAVA_HOME-<unset>}"
```

The `${JAVA_HOME-<unset>}` syntax prints a marker when the variable **is unset**. It does not modify the variable.

Inspect the root directory if set:

```sh
if [ -n "${JAVA_HOME-}" ]; then
    if [ -x "$JAVA_HOME/bin/java" ] &&
       [ -x "$JAVA_HOME/bin/javac" ]; then
        printf 'JAVA_HOME looks like a usable JDK candidate\n'
    else
        printf 'JAVA_HOME missing java or javac\n' >&2
    fi
fi
```

### Limitations of `-x` Checks

- Execute permission does not guarantee the executable matches the architecture or that the runtime works.
- It does not guarantee the file comes from a trusted vendor.
- A JDK might be missing components in a stripped-down or corrupted installation.
- The file can change between check and use.
- A given tool may follow a different `JAVA_HOME` contract.

Run an appropriate version-check command if you want to verify a **usable JDK**.

## 10. Checking Java Version: Watch Out for Java 8 vs. Java 9+

Widely compatible commands:

```sh
java -version
javac -version
```

`java -version` works on Java 8 and newer releases, and prints version info to **stderr** in many launchers. Do not treat empty stdout as proof that Java failed to run.

From Java 9 onward, there is also:

```sh
java --version
```

**Do not enforce `java --version` when Java 8 must be supported**: older launchers do not support the double-dash option.

### What Should You Compare?

- Does the major version match the project requirement?
- Are `java` and `javac` from the expected family/version?
- Do distribution/vendor and architecture match?
- Is the toolchain running Java in the intended environment (host/container/CI)?

Do not blindly parse stdout version strings with a regex tailored to just one vendor or version.

## 11. Quick Reference Comparison Table

| Information | Example command | What you can infer |
| --- | --- | --- |
| `JAVA_HOME` variable path | `printf '%s\n' "$JAVA_HOME"` | Tools that read it may use this home. |
| `java` selected by `PATH` | `command -v java` | Command location/definition reported by the shell. |
| Compiler selected by `PATH` | `command -v javac` | Location/definition of `javac`. |
| Version of `java` on `PATH` | `java -version` | Launcher invoked from the shell and its version info. |
| Version of compiler on `PATH` | `javac -version` | Compiler invoked and its version. |
| Java version inside `JAVA_HOME` | `"$JAVA_HOME/bin/java" -version` | Runtime at the specified JDK root. |
| Compiler inside `JAVA_HOME` | `"$JAVA_HOME/bin/javac" -version` | Compiler at the specified root. |

**One row in the table does not replace all the others.** When diagnosing JDK mismatches, compare both paths and versions.

## 12. `command -v`, `type -a`, and `which` on Linux/macOS

In a POSIX shell:

```sh
command -v java
command -v javac
```

shows how the shell resolves the command name; in some shells, the output can be a function or alias name rather than an executable path.

In **Bash**:

```bash
type -a java
type -a javac
```

lists all command resolutions, revealing aliases/functions as well as multiple files on `PATH`.

### Why Not Rely Only on `which java`?

`which` is typically an external executable or utility with its own semantics; it may be unaware of aliases, functions, or the current shell's command hash cache. That does not make `which` useless, but when debugging shell lookup, **`type -a` and `command -v` reflect shell mechanics more faithfully**.

In Zsh or Fish, equivalent commands and syntax differ; check the manual for your actual shell.

## 13. Bash Command Cache and `PATH` Changes

Bash can cache located executable paths in a **hash table** for speed.

Inspect:

```bash
hash
type -a java
```

If you recently changed executables, `PATH`, or symlinks and suspect the shell is reusing a stale path, in Bash you can run:

```bash
hash -r
```

to clear the current Bash session's command hash table.

### Limitations

- `hash -r` does not change `JAVA_HOME`.
- It does not change symlinks or installed JDKs.
- It does not make already-running processes switch runtimes.
- Not every shell implements `hash -r` with identical semantics.
- It does not alter the Java configuration of a Gradle daemon or IDE.

**Do not use `hash -r` as a substitute for finding the real `java`/`javac` paths.**

## 14. Symlinks and `alternatives` on Linux

On some Linux distributions:

```text
/usr/bin/java
    → /etc/alternatives/java
        → /usr/lib/jvm/example-jdk/bin/java
```

This chain is illustrative; not every machine uses the same mechanism or directory.

Common read-only inspection on Linux:

```sh
ls -l /usr/bin/java
```

On GNU/Linux, you can resolve the final symlink target with:

```sh
readlink -f /usr/bin/java
```

### Portability

`readlink -f` is a GNU coreutils feature and **is not guaranteed to share the same flags on every macOS/BSD system**. If portability is a goal, do not tie scripts to `readlink -f` without checking the OS.

On Debian/Ubuntu-based Linux, you can inspect:

```sh
update-alternatives --display java
```

Other systems may use `alternatives --display java` or another manager. **This is not a universal POSIX API.**

## 15. `java` and `javac` Alternatives Can Diverge

A machine can end up with:

```text
java  → JDK 21
javac → JDK 17
```

If `java` and `javac` in alternatives or command lookup are configured independently, runtime and compiler versions can diverge.

### Read-Only Check

```sh
command -v java
command -v javac
java -version
javac -version
```

If symlinks exist, inspect their targets using your target OS's tools.

### Do Not Change System Alternatives for This Lesson

System configuration commands such as `update-alternatives --config java` change the default executable **for many other processes**. That is an administrative change, not a required lab step.

For an individual project, **selecting the JDK inside the shell/CI session** is usually easier to control.

## 16. macOS: Finding JDKs via `/usr/libexec/java_home`

macOS provides a system utility:

```sh
/usr/libexec/java_home -V
```

to list Java installations recognized by macOS mechanisms. Output may go to stderr; do not assume empty stdout with `-V` means "no JDK installed."

You can request a specific major version when installed:

```sh
/usr/libexec/java_home -v 17
```

The utility typically prints the `Contents/Home` path of a matching JDK.

### Selecting a JDK by Major Version for One Shell

```sh
jdk_home=$(/usr/libexec/java_home -v 17) || {
    printf 'JDK 17 not found through macOS java_home\n' >&2
    exit 2
}
```

Use this pattern **inside a script or subshell**, not as an instruction to reconfigure the whole machine. If the utility is unavailable or the requested version is missing, stop and verify installations rather than silently switching to another JDK.

## 17. Note on macOS GUI Apps and Shell Environment

On macOS, an IDE launched from the GUI (Finder/Dock/launcher) may not receive the same `JAVA_HOME` and `PATH` as a terminal opened from a login/interactive shell. A terminal may run `export JAVA_HOME=...` in a profile file, whereas a GUI application started through another mechanism **does not read that profile**.

### Consequences

- `java -version` in Terminal does not prove the IDE uses the same Java.
- The IDE's JDK setting can be completely independent.
- Builds run from the IDE and builds run from the terminal can differ.
- Do not edit shell profiles to fix a misconfigured **Project SDK** in an IDE.

**Inspect the process actually running the build**, not merely the most convenient terminal window.

## 18. Windows CMD: Inspecting Java and `JAVA_HOME`

In CMD:

```cmd
echo %JAVA_HOME%
where.exe java
where.exe javac
java -version
javac -version
```

**These are observation steps**, unless `java` or `javac` resolves to an untrusted executable. On managed machines, check paths before invoking unfamiliar binaries.

### Points to Distinguish

- `%JAVA_HOME%` is expanded by CMD from the CMD process environment.
- `where.exe java` locates matching files along search paths.
- `java -version` runs whichever command CMD selects via lookup rules.
- `javac -version` can resolve to a different JDK.
- `where.exe` may print multiple matches.
- Some Windows systems have shims/launchers or a `javapath` directory; do not assume the first hit is the JDK root.

In particular, `echo %JAVA_HOME%` printing a string **does not prove** that directory exists or holds a complete JDK.

## 19. Windows: Quoting JDK Paths Containing Spaces

A path such as:

```text
C:\Program Files\ExampleJDK\jdk-21
```

contains spaces, so when invoking by full path in CMD:

```cmd
"%JAVA_HOME%\bin\java.exe" -version
"%JAVA_HOME%\bin\javac.exe" -version
```

If `JAVA_HOME` is mistakenly empty, commands can form unintended paths. In production batch files, **check first**:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

if not defined JAVA_HOME (
    echo JAVA_HOME is not defined. 1>&2
    exit /b 2
)

if not exist "%JAVA_HOME%\bin\javac.exe" (
    echo JDK compiler not found at JAVA_HOME. 1>&2
    exit /b 3
)

"%JAVA_HOME%\bin\javac.exe" -version
set "rc=%ERRORLEVEL%"

endlocal & exit /b %rc%
```

This check assumes **trusted paths/config**. With variables from untrusted sources, CMD percent expansion, delayed expansion, quotes, and metacharacters still require dedicated design and testing; never feed arbitrary input into batch files and assume quotes make it completely safe.

## 20. Windows `PATHEXT` and Shims

In CMD:

```cmd
echo %PATHEXT%
```

`PATHEXT` affects program lookup when typing `java` instead of `java.exe`. A directory on `PATH` may contain `.cmd`, `.bat`, or `.exe` wrappers sharing the same base name.

On Windows you may also encounter:

- Aliases or executable shims created by a package manager.
- A `javapath` directory managed by an installer.
- A `.cmd` wrapper selecting Java per project.
- Another `java.exe` in a directory earlier than the intended JDK.
- Another terminal holding an older environment block.

**Do not delete `javapath` or wrappers just because you spot them on `PATH`.** First determine which tool owns them, their purpose, and that tool's official configuration method.

## 21. PowerShell: `where` vs. `where.exe`

In PowerShell, `where` can be an alias for `Where-Object`; to invoke the Windows executable finder, use the full name:

```powershell
where.exe java
where.exe javac
```

To see how PowerShell resolves a command name:

```powershell
Get-Command -All java
Get-Command -All javac
```

You can filter specifically to applications:

```powershell
Get-Command -Name java -CommandType Application -All
```

### Do Not Look at Only One Match

If `Get-Command -All java` returns multiple rows, inspect `Source`, `Path`, and command type carefully. If an alias or function named `java` exists, PowerShell's actual invocation can differ from CMD.

**Each shell has its own command precedence rules**, even when sharing the same process `PATH`.

## 22. PowerShell: `$env:JAVA_HOME` Is Not `%JAVA_HOME%`

Reading variables in PowerShell:

```powershell
$env:JAVA_HOME
$env:Path
```

Whereas:

```powershell
'%JAVA_HOME%'
```

is a **literal string** in PowerShell, not expanded using CMD syntax.

### Invoking Java at an Explicit Path

```powershell
$javaExe = Join-Path $env:JAVA_HOME 'bin\java.exe'

if (-not (Test-Path -LiteralPath $javaExe -PathType Leaf)) {
    throw "Java executable not found under JAVA_HOME"
}

& $javaExe '-version'
$rc = $LASTEXITCODE
Write-Output "Exit code: $rc"
```

The call operator `&` is essential when an executable path containing spaces is stored in a variable. Do not build a whole string `"C:\Program Files\...\java.exe -version"` and try to pass it to `&`: `&` expects a command name/path, and does not split a string into executable plus arguments.

## 23. Windows: `Process`, `User`, and `Machine` Environments

Windows has distinct variable storage scopes:

| Scope | Purpose | Key point |
| --- | --- | --- |
| `Process` | Current CMD/PowerShell session and children. | Can be modified for session tests without touching User/Machine Registry. |
| `User` | Persistent configuration for the Windows account. | Affects future processes launched with an updated environment. |
| `Machine` | Persistent machine-wide configuration. | Broad impact and typically requires administrator rights. |

In PowerShell:

```powershell
[Environment]::GetEnvironmentVariable('JAVA_HOME', 'Process')
[Environment]::GetEnvironmentVariable('JAVA_HOME', 'User')
[Environment]::GetEnvironmentVariable('JAVA_HOME', 'Machine')
```

These commands are **read-only**.

### Why Can Three Different Values Appear?

- User variables can override or differ from Machine variables under Windows environment rules.
- Processes launched **before a change** keep the older value.
- IDE/terminal launchers may customize the environment themselves.
- Build runners may inject variables different from User/Machine values.

Do not overwrite the entire Windows `PATH` just to make two lines of output "look the same."

## 24. Do Not Use `setx PATH "%PATH%;..."` as a General Recipe

On Windows, `setx` writes persistent environment configuration. However, Microsoft documentation warns of major pitfalls:

- `setx` has a **1,024-character limit** in documented scenarios; longer values can be silently truncated.
- `setx` can **expand** references like `%JAVA_HOME%` instead of storing them as references.
- `%PATH%` in CMD may already combine multiple scopes plus process-local additions.
- Already-open windows do not automatically receive the full persistent update.
- Writing all of `%PATH%` into **User `PATH`** can duplicate Machine `PATH` entries.

Therefore, **do not run**:

```cmd
rem Dangerous PATH anti-pattern:
rem setx PATH "%PATH%;C:\Program Files\ExampleJDK\jdk-21\bin"
```

just to solve a project needing another JDK.

### Preferred Approach

Select the JDK in **Process scope** or per-project/build-tool configuration. When you genuinely must update User/Machine `PATH`, **back up the raw value, scope, and Registry value type**, verify length, and prepare a rollback plan beforehand.

## 25. When `JAVA_HOME` and `PATH` Conflict

Suppose:

```text
JAVA_HOME=/opt/jdks/jdk-17

PATH=/opt/jdks/jdk-21/bin:/usr/bin:/bin
```

Then:

```sh
java -version
```

may run JDK 21, while:

```sh
"$JAVA_HOME/bin/java" -version
```

runs JDK 17.

A build tool reading `JAVA_HOME` may run Java 17 while a script invoking `java` by short name runs Java 21. Both commands may **succeed**, yet pipeline steps behave inconsistently.

### How to Handle It

1. Identify the **project's JDK contract**.
2. Check how each tool selects Java.
3. Record which executable `PATH` resolves.
4. Check `"$JAVA_HOME/bin/java"`.
5. Choose how to supply **the right JDK for each task that needs it**.
6. Verify compile and runtime outcomes inside the actual executing process.

Do not force every tool onto the same JDK if the project **intentionally** uses separate toolchains for compilation and testing. The goal is **intentional, reproducible, and verified** behavior.

## 26. `java` and `javac` Version Mismatch

A scenario:

```text
java -version   → Java 21
javac -version  → javac 17
```

Possible causes include:

- `PATH` has executables/shims from two different installations.
- `alternatives` for `java` and `javac` are configured independently.
- `java` is overridden by an alias or function.
- A toolchain manager manages the launcher without managing the compiler.
- Only a runtime or an incomplete package is installed.
- Shell/process cache or stale environment.

### Do Not Immediately Blame `JAVA_HOME`

Inspect:

```sh
command -v java
command -v javac
java -version
javac -version
```

On Windows, run `Get-Command -All` or `where.exe`. Compare against the executables under `JAVA_HOME`. **Fix only the mechanism causing the mismatch**, without deleting JDKs still used by other projects.

## 27. `java.home` Inside the JVM Is Not Mechanically Identical to `JAVA_HOME`

A Java runtime has the system property:

```text
java.home
```

On modern launchers, you can inspect it with:

```sh
java -XshowSettings:properties -version
```

and look for `java.home`. Output may appear on **stderr** and contain extensive environment details.

### Why Are the Two Concepts Different?

- `JAVA_HOME`: environment variable set by a shell or tool; may be empty or stale.
- `java.home`: property of the **actually running JVM**, shaped by runtime/version layout.
- In JDK 8, runtime layout could cause `java.home` to point to a `jre` subdirectory inside the JDK.
- From Java 9+, layout and distributions changed.

Do not take `java.home` and always assume it equals the **JDK root containing `javac`**, especially across multiple major versions.

## 28. Precedence: `PATH` Is One Part, Not the Whole Picture

Command lookup and Java selection can be governed by:

- Shell aliases and functions.
- Explicitly specified executable paths.
- `PATH` order.
- Symlinks/alternatives.
- Version manager shims.
- `PATHEXT` and Windows rules.
- Parent process environment.
- IDE/build-tool settings.

### The Safe Question to Ask

When a build fails, **do not just ask "Is the JDK in `PATH`?"** Ask:

> "Which executable did the process actually invoke, and did the tool select a different JDK after launch?"

For example, the Gradle launcher can start on one Java and then use a **different Java toolchain** to compile. `PATH` is not the answer for every layer.

## 29. What Are JDK Version Managers?

Version managers let you select a JDK per user, project, or session without manually editing machine-wide `PATH`.

Common examples:

| Tool | Typical environment | General idea |
| --- | --- | --- |
| SDKMAN! | Linux/macOS and some Unix-like systems | Manages multiple SDKs/JDKs with shell commands to switch versions. |
| jenv | Unix-like and supported environments | Uses shims/settings to pick Java per global/local/shell scope. |
| asdf | Unix-like with suitable Java plugin | Selects versions via config files and shims. |
| mise | Multi-tool, OS/version dependent | Manages tool versions and per-project environments. |
| Enterprise/IDE tooling | Platform dependent | Pins JDK by policy or project settings. |

**None of these tools is guaranteed to be installed on every machine.** Do not treat tool names in this table as guarantees of versions, command syntax, or current behavior: read the docs for the exact tool and version before using it.

## 30. What Is a Shim and Why Might `which java` Be Insufficient?

A manager may place a shims directory at the front of `PATH`:

```text
~/.jenv/shims
~/.asdf/shims
~/.local/share/mise/shims
```

Paths are illustrative and vary by tool/installation.

When you run:

```sh
command -v java
```

you may see a **shim**. The shim then chooses a JDK based on global, local, or shell settings.

### Consequences

- `PATH` resolving to a shim first **does not mean an error**.
- `JAVA_HOME` may or may not be synced by the manager depending on tool/integration.
- A `.java-version`, `.tool-versions`, or project config file can change which JDK is selected.
- Running the command in a different directory can pick a different JDK.
- CI without the same manager/plugin may ignore version files.

**Diagnosis must inspect both the shim and the version-selection mechanism behind it.**

## 31. Why Can Manual `PATH` Edits Break a Version Manager?

If you manually prepend:

```sh
PATH="/opt/jdks/jdk-21/bin:$PATH"
export PATH
```

`jdk-21/bin` can end up **ahead of the version manager's shims**. Then `java` runs JDK 21 even if the project specifies JDK 17.

Conversely, if the manager places shims first, you may set `JAVA_HOME` yet `java` still goes through the shim and selects a different JDK.

### Principles

- If your team standardizes on a version manager, **use the manager's official interface** instead of manually inserting another JDK into `PATH`.
- For standalone scripts, you can invoke `"$JAVA_HOME/bin/java"`/`javac` directly to reduce lookup ambiguity.
- Do not write profiles that both initialize a manager and prepend a hard-coded JDK without checking order.
- Use project metadata or CI config to declare Java requirements explicitly.

Do not uninstall a manager simply because a shim shows up on `PATH`; check which projects rely on it first.

## 32. Isolated Environment for One Command in a POSIX Shell

Given a trusted JDK at `$jdk`, you can run **in a child process**:

```sh
jdk='/opt/jdks/jdk-17'

if [ ! -x "$jdk/bin/java" ] ||
   [ ! -x "$jdk/bin/javac" ]; then
    printf 'Selected JDK is not usable: %s\n' "$jdk" >&2
    exit 2
fi

env JAVA_HOME="$jdk" PATH="$jdk/bin:$PATH" \
    sh -c '
        printf "JAVA_HOME=%s\n" "$JAVA_HOME"
        command -v java
        command -v javac
        java -version
        javac -version
    '
```

This is a **script template**; replace the path with a real JDK. It writes neither `JAVA_HOME` nor `PATH` to profiles or system configuration.

### Benefits

- The parent shell keeps its original environment.
- The child receives matching `JAVA_HOME` and `PATH` for **the same JDK**.
- Multiple projects can run in separate child shells concurrently.
- Requires no root privileges or global symlink edits.
- Easy to replicate in CI/containers when JDK paths are explicitly managed.

**Security note:** `PATH` appends to the old `PATH`; if the existing `PATH` contains untrusted directories, sanitize the input environment. Prepending to `PATH` does not replace verifying the target executable.

## 33. `env VAR=value command` vs. Sourcing a Profile

In a POSIX shell:

```sh
env JAVA_HOME="$jdk" PATH="$jdk/bin:$PATH" \
    "$jdk/bin/java" -version
```

`env` launches one process with those environment variables set for **that command only**. It does not alter the parent shell's environment.

By contrast:

```sh
JAVA_HOME="$jdk"
PATH="$jdk/bin:$PATH"
export JAVA_HOME PATH
```

modifies variables **in the current shell** and affects subsequent child processes.

### When to Choose Which?

| Need | Suitable approach |
| --- | --- |
| Test a JDK once | `env JAVA_HOME=... PATH=... command`. |
| Run multiple commands under one isolated JDK | Child shell `sh -c` or a dedicated subshell. |
| Work interactively for a session | Switch versions via manager or controlled session vars. |
| Persist choice across new terminals | Managed user/project config; back up before persistent edits. |
| Multi-project builds | Per-project JDK/toolchain, without altering machine default unnecessarily. |

Pick the **narrowest scope that satisfies the requirement**.

## 34. A POSIX Script That Runs Only with a Valid Selected JDK

Here is a **reference pattern** for a script accepting a JDK home argument:

```sh
#!/bin/sh
set -eu

if [ "$#" -ne 1 ]; then
    printf 'Usage: %s JDK_HOME\n' "$0" >&2
    exit 2
fi

jdk=$1

if [ ! -x "$jdk/bin/java" ] ||
   [ ! -x "$jdk/bin/javac" ]; then
    printf 'Not a usable JDK home: %s\n' "$jdk" >&2
    exit 3
fi

JAVA_HOME=$jdk
PATH=$JAVA_HOME/bin${PATH:+:$PATH}
export JAVA_HOME PATH

printf 'Selected JAVA_HOME=%s\n' "$JAVA_HOME"
if "$JAVA_HOME/bin/java" -version; then
    java_rc=0
else
    java_rc=$?
fi

if "$JAVA_HOME/bin/javac" -version; then
    javac_rc=0
else
    javac_rc=$?
fi

if [ "$java_rc" -ne 0 ] || [ "$javac_rc" -ne 0 ]; then
    printf 'Selected JDK failed version checks\n' >&2
    exit 4
fi

printf 'Selected JDK is usable for this process\n'
```

### Contract and Limitations

- Requires **one** JDK home containing executable launcher and compiler.
- Does not verify that the major version satisfies a **project's** contract; validate major/vendor/architecture per real requirements.
- `java -version` and `javac -version` may print to stderr.
- Paths containing spaces are quoted.
- Does not alter the parent shell's `PATH` when **executed** rather than `source`d.
- Does not change Java versions for an already-running IDE or daemon.
- Using `if` branches preserves and inspects exit codes explicitly even under `set -e`; do not place a failing command right before `$?` where `set -e` would exit the script prematurely.

**Never `source` a script containing `exit` in an interactive terminal.** Run it as a separate process with a trusted JDK home argument.

## 35. Why Can Sourcing `~/.bashrc` Repeatedly Keep Lengthening `PATH`?

A simple snippet:

```bash
export JAVA_HOME="$HOME/jdks/jdk-21"
export PATH="$JAVA_HOME/bin:$PATH"
```

when sourced multiple times can produce:

```text
/home/me/jdks/jdk-21/bin:/home/me/jdks/jdk-21/bin:...
```

Duplicate entries might not immediately break lookup, yet:

- `PATH` grows unnecessarily long.
- Priority order becomes confusing when switching JDKs.
- Manager shims become harder to debug.
- Errors arise when automation sources multiple profiles.
- Easy to overwrite persistent `PATH` with duplicated entries.

### Better Practice

Startup configuration should be **idempotent**: sourcing it repeatedly must not duplicate entries or unexpectedly alter ordering. For project-local Java, it is even better **not to edit persistent profiles** and instead use a manager or command-scoped environment.

## 36. Bash Helper to Avoid Adding Duplicate `PATH` Entries

In Bash, you can check element by element using an array rather than substring matching:

```bash
path_has_entry() {
    local needle=$1
    local entry
    local -a parts=()

    IFS=: read -r -a parts <<< "${PATH-}"

    for entry in "${parts[@]}"; do
        [[ "$entry" == "$needle" ]] && return 0
    done

    return 1
}

path_prepend_once() {
    local dir=$1

    [[ -n "$dir" && -d "$dir" ]] || return 2

    if ! path_has_entry "$dir"; then
        PATH=$dir${PATH:+:$PATH}
        export PATH
    fi
}
```

Example with a verified JDK:

```bash
export JAVA_HOME="$HOME/jdks/jdk-21"
path_prepend_once "$JAVA_HOME/bin"
```

### Important Limitations

- This is a Bash helper, **not portable POSIX `sh`** (`[[...]]`, arrays, here-strings).
- It checks **exact entry strings**; `jdk/bin` vs. `jdk/bin/` or two symlinks to the same directory still differ.
- It does not remove an older JDK entry already present in `PATH`.
- It does not verify `java`/`javac` inside the directory have the right version.
- Empty entries (`::`) carry special meaning/risk on many systems; the helper is not a full `PATH` sanitizer.
- If `JAVA_HOME` changes, prepending a new directory still leaves the previous JDK behind it.

To **switch versions multiple times** in one session, a version manager or saving/restoring the original `PATH` before rebuilding it is cleaner than endless prepending.

## 37. The Trap of Substring Matching on `PATH`

Suppose `PATH` is:

```text
/opt/jdk-210/bin:/usr/bin
```

And you want to test whether it contains:

```text
/opt/jdk-21/bin
```

A naive substring check can return a false positive because one string is a prefix of another (or similarly structured).

### Match by Full Element

On Unix-like systems, the separator is typically `:`; on Windows, `;`. Splitting `PATH` into **individual elements and comparing whole elements** avoids substring collisions.

Patterns like `case ":$PATH:" in *":$candidate:"* )` also interact with **glob pattern metacharacters** if `$candidate` contains special characters. In critical tools, use literal comparison routines and validated inputs instead of embedding untrusted paths in shell patterns.

## 38. Never Leave Empty Entries or Untrusted `.` in `PATH`

In many Unix-like environments, an empty `PATH` element (such as `::` or a leading/trailing `:`) means search the **current directory**; an explicit `.` entry also searches the current directory.

In a directory where others can place executables:

```text
PATH=.:/usr/bin:/bin
```

can trick the shell into running an untrusted file when a user types a familiar command name.

### Relevance to JDKs

When adjusting `PATH` for Java, avoid placing:

- Build output directories writable by other users at the front.
- Temporary or unverified download folders.
- Empty entries resulting from an empty `JAVA_HOME` variable.
- Directories holding shims from unknown sources.
- `.` in `PATH` without strict policy controls.

**`PATH` is both a command-lookup mechanism and a security boundary**, not merely a config string.

## 39. Child Process Environment Variables Never Flow Back to the Parent Shell

A script:

```sh
sh -c '
    JAVA_HOME=/opt/jdks/jdk-17
    export JAVA_HOME
    printf "%s\n" "$JAVA_HOME"
'
```

prints JDK 17 inside the child. Yet the parent terminal retains its old value once the child exits.

The same applies when:

- Python or Node.js spawns a process with a custom environment.
- Task Scheduler runs a job.
- A CI runner creates a fresh process per step.
- An IDE launches a compiler or Gradle daemon with its own environment.
- A container starts from an image and runtime environment config.

**Never assume "I ran `export` in script A, so script B running later in another process will automatically have the variable."** Trace parent–child relationships and where variables are actually passed.

## 40. Bash Login, Interactive, and Non-Interactive Startup

Some people put `JAVA_HOME` in `~/.bashrc` and are surprised when a CI script runs:

```sh
sh -c 'echo "$JAVA_HOME"'
```

and gets nothing. Possible reasons:

- `sh` is not Bash.
- Non-interactive shells do not load interactive startup files.
- Login and non-login shells read **different startup files**.
- CI sets a different `HOME` or skips profiles.
- The script runs under a different user or service account.
- Containers receive variables only from image/run configuration.

### Do Not Hard-Code One Recipe for Every Shell

Bash, Zsh, Fish, PowerShell, CMD, Git Bash, and CI runners each have different startup rules. **Automation environments should declare requirements explicitly where the job starts**, rather than expecting a personal profile to be sourced.

If CI needs Java 17, configuring the toolchain/setup-java step and verifying the **job's own** process environment is far more reliable than sourcing `~/.bashrc`.

## 41. Windows: Temporarily Switching JDK Only Within the PowerShell Process

An example that **does not touch the Registry**, for Windows PowerShell or PowerShell 7 on Windows:

```powershell
$selectedJdk = 'C:\Program Files\ExampleJDK\jdk-21'

$javaExe  = Join-Path $selectedJdk 'bin\java.exe'
$javacExe = Join-Path $selectedJdk 'bin\javac.exe'

if (
    -not (Test-Path -LiteralPath $javaExe -PathType Leaf) -or
    -not (Test-Path -LiteralPath $javacExe -PathType Leaf)
) {
    throw 'Selected path is not an installed JDK'
}

$oldHome = [Environment]::GetEnvironmentVariable('JAVA_HOME', 'Process')
$oldPath = [Environment]::GetEnvironmentVariable('Path', 'Process')

try {
    [Environment]::SetEnvironmentVariable(
        'JAVA_HOME', $selectedJdk, 'Process'
    )

    $newPath = (Join-Path $selectedJdk 'bin') +
        [IO.Path]::PathSeparator + $oldPath

    [Environment]::SetEnvironmentVariable(
        'Path', $newPath, 'Process'
    )

    & $javaExe '-version'
    $javaRc = $LASTEXITCODE

    & $javacExe '-version'
    $javacRc = $LASTEXITCODE

    if ($javaRc -ne 0 -or $javacRc -ne 0) {
        throw "JDK failed: java=$javaRc javac=$javacRc"
    }
}
finally {
    [Environment]::SetEnvironmentVariable(
        'JAVA_HOME', $oldHome, 'Process'
    )

    [Environment]::SetEnvironmentVariable(
        'Path', $oldPath, 'Process'
    )
}
```

### Key Points

- Variables change only in the **current PowerShell process**; only children spawned during that block inherit them.
- Restores inside `finally` on normal exit or handled exceptions.
- Leaves User/Machine persistent environment untouched.
- Requires no administrator privileges.
- `JAVA_HOME` and `PATH` align on the chosen JDK during the check.
- Invokes Java via **explicit paths**, reducing the chance of hitting another shim.

If the process is killed abruptly, `finally` may not execute; even then, it was a process-local change, not a Registry edit. Any child process or daemon spawned during the block can **keep running with the inherited environment**.

## 42. CMD: Selecting a JDK Inside a Child Session

In Windows CMD, use a child CMD to avoid polluting the parent terminal:

```cmd
cmd.exe /d /c "set JAVA_HOME=C:\ExampleJDK\jdk-21 & set PATH=C:\ExampleJDK\jdk-21\bin;%PATH% & java -version"
```

This is purely a **structural example**; the JDK path is not assumed to exist. With `cmd /c`, `%PATH%` can be **expanded by the parent CMD before** the child receives the command text; paths containing spaces, `&`, `%`, or `!` require extreme care. Therefore, **never treat string concatenation like that as a safe API for dynamic data**.

### More Reliable Alternatives

- Write a reviewed batch script using trusted config and `setlocal`.
- Use PowerShell APIs to set `Process`-scope environment.
- Use CI tooling with built-in JDK selection.
- When spawning from a program, use a process API accepting an **environment map** instead of stringifying commands for `cmd /c`.

Best practice is **never passing arbitrary paths through multiple layers of the CMD parser**.

## 43. A Controlled Batch Example for Selecting Java

When you need a **project-owned** batch script using a **trusted, explicitly configured** JDK path:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

rem Static illustrative path only.
set "JAVA_HOME=C:\ExampleJDK\jdk-21"

if not exist "%JAVA_HOME%\bin\java.exe" (
    echo java.exe not found in selected JDK. 1>&2
    exit /b 2
)

if not exist "%JAVA_HOME%\bin\javac.exe" (
    echo javac.exe not found in selected JDK. 1>&2
    exit /b 3
)

set "PATH=%JAVA_HOME%\bin;%PATH%"

"%JAVA_HOME%\bin\java.exe" -version
set "java_rc=%ERRORLEVEL%"

"%JAVA_HOME%\bin\javac.exe" -version
set "javac_rc=%ERRORLEVEL%"

if not "%java_rc%"=="0" exit /b %java_rc%
if not "%javac_rc%"=="0" exit /b %javac_rc%

echo JDK check passed.
endlocal & exit /b 0
```

### Caution with the CMD Parser

A path containing special characters such as `%`, `!`, `&`, `"`, `(`, or `)` may need special handling; **quotes alone do not make untrusted data safe** across CMD parsing and percent expansion. Never assemble user input into `set`, `call`, or `cmd /c` by trial and error.

A batch file run as a separate process versus via `call` from another batch file has different environment and control-flow effects. `setlocal` limits modifications to the batch scope when paired cleanly with `endlocal`.

## 44. PowerShell `Start-Process` and the Child's Environment

When using:

```powershell
Start-Process -FilePath $javaExe -ArgumentList '-version' -Wait
```

keep in mind:

- `Start-Process` has specific semantics for `-ArgumentList`; **string arrays may be joined**, losing boundaries on arguments with spaces.
- To capture the exit code, typically pass `-Wait -PassThru` and read `.ExitCode`.
- It does not test `PATH` lookup for `java`, because `-FilePath` specifies the executable directly.
- Modern PowerShell versions add environment options for spawned processes; do not assume those parameters exist in Windows PowerShell 5.1.
- A spawned process can outlive the parent's temporary environment edits depending on lifecycle management.

When you just need a synchronous command, `& $javaExe -version` and `$LASTEXITCODE` are usually simpler.

## 45. Maven: `JAVA_HOME` Matters, Yet Not Necessarily for Every Compile JDK

Maven typically uses a launcher such as `mvn` or wrapper `mvnw`/`mvnw.cmd`. Many Maven launch paths read `JAVA_HOME` to pick the Java running Maven itself.

Inspect Maven **if installed**:

```sh
mvn -version
```

or in PowerShell:

```powershell
mvn -version
```

Output typically shows Maven version, Java version, and Java home, though format varies by Maven and runtime.

### Three Tiers to Distinguish

1. **Java running Maven itself.**
2. **JDK used by the compiler plugin.**
3. **JDK selected via Maven Toolchains or plugin-specific configuration.**

A project can intentionally run Maven on JDK A while compiling with JDK B. Therefore `mvn -version` is a good starting observation, not proof of the actual Java compiler used for every module.

## 46. Maven Toolchains: Selecting a JDK for Specific Tasks

Maven Toolchains allows declaring required JDKs in build config and selecting matching toolchains. Depending on plugin support, compilation or tests can use a different JDK from the Java running Maven.

### Example Scenario

```text
Maven launcher JVM: JDK 21
Compiler toolchain: JDK 17
Target application runtime: Java 17
```

This can be a completely valid design as long as compiler flags and compatibility match.

### What to Verify

- Does the toolchains configuration exist and is it provisioned in CI?
- Does the plugin in use support toolchains?
- Which compiler executable/JDK appears in build logs?
- Do source/target/release levels match the target Java runtime?
- Do other machines have the required toolchain installed?

Do not change global `JAVA_HOME` just to force the Maven compiler onto another version when the project **already uses toolchains**.

## 47. Gradle: Launcher JVM, Daemon JVM, and Toolchain Can All Differ

Gradle adds a daemon and Java Toolchains. A single setup can choose different JDKs for:

- The JVM starting the Gradle client/launcher.
- The JVM running the Gradle daemon.
- The toolchain used for Java compilation.
- The toolchain used for tests or `JavaExec` tasks, depending on configuration.
- The IDE's Gradle JVM setting when the IDE invokes Gradle.

### Why Might `java -version` Differ from Compilation?

Gradle can select compilers via **Java Toolchains** based on requested version, vendor, and implementation and JDK discovery. Thus, a terminal running Java 21 does not prove compilation uses 21.

### Observation Tip

When running build tooling is permitted:

```sh
./gradlew --version
```

or on Windows:

```powershell
.\gradlew.bat --version
```

A wrapper may download a Gradle distribution if not yet cached; **that is not a strictly read-only action** on the system. Run only when the project and policy permit.

Version output is a starting point; to confirm the **actual compiler toolchain**, check task/compiler configuration and logs.

## 48. Gradle `org.gradle.java.home` vs. Java Toolchains

A project may configure:

```properties
org.gradle.java.home=/path/to/selected/jdk
```

in supporting contexts. This setting controls the **JVM used by Gradle** per Gradle's version/mechanism, which is not synonymous with setting every Java toolchain to that same JDK.

Conversely, Java toolchain configuration may declare:

```kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}
```

to request a compiler/toolchain by major version for the Java project.

### Do Not Confuse the Layers

- `JAVA_HOME`: environment convention.
- `PATH`: shell executable lookup.
- `org.gradle.java.home`: configuration for the JVM running Gradle.
- Gradle Java Toolchains: selects the JDK for supported tasks.
- IDE Gradle JVM: can govern Gradle invocations inside the IDE.
- Application Java runtime: may be a completely separate deployment environment.

**Not every setting overrides every other setting in all versions.** Check logs, versions, and whether plugins actually honor toolchains.

## 49. IDEs Commonly Have Multiple Independent Java Settings

An IDE may configure separately:

- **Project SDK**.
- **Module SDK**.
- **Gradle JVM** or Maven runner JRE/JDK.
- **Compiler JDK**.
- **Run/Debug configuration JRE/JDK**.
- **The runtime running the IDE itself**.

Consequently, IntelliJ IDEA, Eclipse, or VS Code opening and running a project **does not prove** the terminal or CI uses the same JDK.

### Investigation Path

1. Check Project SDK / Language level.
2. Check build tool JVM settings.
3. Check module/toolchain/compiler settings.
4. Check Run/Debug configuration runtime.
5. Compare versions/paths in build logs.
6. Check `JAVA_HOME` and `PATH` of the **IDE process** if diagnostics are available.

Never arbitrarily change account-wide `JAVA_HOME` to compensate for a missing project setting.

## 50. Java Source Level, Target Level, and JDK Version Are Distinct Concepts

A project can use JDK 21 to compile code **compatible with Java 17** when the compiler is configured properly.

Modern `javac` supports:

```sh
javac --release 17 Example.java
```

when the compiler supports the target version. `--release` is the right mechanism for constraining APIs and bytecode compatibility to a supported major release.

### Distinguish

- **JDK executing `javac`**: compiler binary/version running.
- **Source language level**: permitted Java syntax features.
- **Target class-file version**: bytecode output compatibility.
- **Available APIs**: standard library APIs of the target release.
- **Application deployment runtime**: JVM executing the class files.

An *unsupported class file major version* error is not necessarily fixed by editing `PATH`; it can occur because the compiler targeted a higher bytecode version than the deployment runtime supports, or a tool/plugin ran on an incompatible Java version.

## 51. The "Right" Java Version Depends on the Project Contract

There is no single "correct" Java major version for all workloads.

A contract should specify:

- Required **JDK major version**.
- Required or permitted vendor/distribution.
- Supported architecture/OS.
- Minimum application runtime.
- Toolchains for compilation/testing/packaging.
- Maven/Gradle and relevant plugin versions.
- How the JDK is provisioned in CI/containers.
- Update and security patch policy.
- Environment verification commands and expected exit codes.

### Why Prefer Specific Versions Over Vague Labels?

Two JDKs of the same major version from different patch updates or vendors can differ in default options, trust stores, crypto providers, TLS policies, or bug fixes. For strict reproducibility, **pin versions/distributions** through an appropriate maintenance workflow instead of pointing `JAVA_HOME` at a directory named `latest`.

## 52. CI: The Environment Must Be Configured Where the Job Executes

A CI workflow can use a different shell from a developer workstation. Example:

```text
Developer Bash login shell
  → JAVA_HOME from version manager
  → PATH from personal profile

CI runner
  → non-interactive shell
  → PATH configured by runner/image
  → JAVA_HOME from setup step or container image
```

### Sustainable Approach

- Use official CI JDK setup actions or managed JDK container images.
- Pin major/patch/vendor per project requirements.
- Export variables at the proper **scope/lifetime** for the job and subsequent steps.
- Log non-sensitive metadata: Java version, `javac` version, executable path.
- Check wrapper/build-tool versions and toolchains.
- Never rely on a developer's `~/.bashrc`.
- Do not modify a shared runner's global Java default when jobs can use scoped environments.

Do not assume a specific CI plugin is installed everywhere; choose mechanisms supported by your actual runner.

## 53. Containers: The JDK Inside an Image Differs from the Host's JDK

Suppose the host has:

```text
JAVA_HOME=/opt/jdks/jdk-21
```

while the container image has:

```text
JAVA_HOME=/opt/java/openjdk
```

When running a build **inside the container**, the process sees the container's environment and filesystem; it does not use the host JDK just because the host defines that variable.

### Check in the Right Place

Inside the executing process/container:

```sh
printf 'JAVA_HOME=%s\n' "${JAVA_HOME-<unset>}"
command -v java
java -version
command -v javac
javac -version
```

Avoid checking only in the host terminal and assuming the container matches.

### Caution with Bind Mounts

Mounting a JDK directory from the host into a container can fail due to architecture/OS differences, permissions, dynamic libraries, or file paths. The standard practice is a **base image containing the right JDK** or a project-supported provisioning step.

## 54. Services and Daemons Have Their Own Environments

A systemd service, Windows Service, Java app server, or Gradle daemon may have been started **before** you modified `JAVA_HOME` or `PATH` in a terminal.

Running processes typically keep the environment **from their creation time**, and do not synchronize with edits in another shell.

### Scenario

- A newly opened terminal sees Java 21.
- A service still uses Java 17 because its start executable/config did not change.
- An already-running Gradle daemon may still run on the JVM from its earlier start or follow Gradle's daemon compatibility rules.
- Restarting an IDE does not necessarily restart an independent server or container.

**Do not restart production services just to test this lesson.** In real operations, inspect the service's start command, lifecycle policy, and change/rollback procedures.

## 55. Step-by-Step Diagnostics for `java` and `javac` on Windows

In PowerShell, these read-only commands build a summary:

```powershell
Write-Output "PowerShell=$($PSVersionTable.PSVersion)"
Write-Output "JAVA_HOME=$env:JAVA_HOME"

Get-Command -All java -ErrorAction SilentlyContinue
Get-Command -All javac -ErrorAction SilentlyContinue

if (Get-Command java -CommandType Application -ErrorAction SilentlyContinue) {
    & java '-version'
    $javaRc = $LASTEXITCODE
    Write-Output "java_rc=$javaRc"
}

if (Get-Command javac -CommandType Application -ErrorAction SilentlyContinue) {
    & javac '-version'
    $javacRc = $LASTEXITCODE
    Write-Output "javac_rc=$javacRc"
}

if ($env:JAVA_HOME) {
    $candidate = Join-Path $env:JAVA_HOME 'bin\javac.exe'
    Write-Output "JAVA_HOME javac exists=$(
        Test-Path -LiteralPath $candidate -PathType Leaf
    )"
}
```

### Note Before Running

`Get-Command` shows what resolves in the current PowerShell environment; before executing commands in an untrusted environment, verify their source. This snippet is safe only if `java` and `javac` point to trusted tools.

If `JAVA_HOME` contains internal paths unsuitable for public logs, **do not print the raw value**; log boolean checks or redacted metadata instead.

## 56. Step-by-Step Diagnostics in a POSIX Shell

This **read-only** shell snippet avoids modifying the environment:

```sh
#!/bin/sh

printf 'JAVA_HOME=%s\n' "${JAVA_HOME-<unset>}"

printf 'java resolved as: '
command -v java || printf '<not found>\n'

printf 'javac resolved as: '
command -v javac || printf '<not found>\n'

if command -v java >/dev/null 2>&1; then
    java -version
    java_rc=$?
    printf 'java_rc=%s\n' "$java_rc"
fi

if command -v javac >/dev/null 2>&1; then
    javac -version
    javac_rc=$?
    printf 'javac_rc=%s\n' "$javac_rc"
fi

if [ -n "${JAVA_HOME-}" ]; then
    [ -x "$JAVA_HOME/bin/java" ] &&
        printf 'JAVA_HOME java exists and is executable\n'

    [ -x "$JAVA_HOME/bin/javac" ] &&
        printf 'JAVA_HOME javac exists and is executable\n'
fi
```

### Key Points

- `command -v java` can return a shell alias/function rather than a binary path.
- `java -version` may print to stderr.
- If a command fails, capture `$?` **immediately after the command**.
- In production scripts, replace observational `printf` calls with explicit error conditions when a JDK is mandatory.
- Never expose sensitive runner paths or usernames in public logs.

## 57. Symptom and Hypothesis Table

| Symptom | Possible cause | Right check |
| --- | --- | --- |
| `JAVA_HOME` is right yet `java -version` is wrong. | `PATH`/shim/symlink picks another executable. | `command -v`/`Get-Command`, compare with `$JAVA_HOME/bin/java`. |
| `java` exists yet `javac` is missing. | Runtime-only install, `PATH` missing compiler, bad shim. | `command -v javac`, inspect JDK root and compiler. |
| `java` and `javac` have different major versions. | Alternatives/`PATH`/shims diverged. | Compare real resolved paths and manager settings. |
| Terminal works yet IDE fails. | Different Project SDK / Gradle JVM / runner settings. | Check IDE settings and live process. |
| Maven uses a different Java from shell. | Launcher uses `JAVA_HOME` or different wrapper/env. | `mvn -version`, startup script, toolchains. |
| Gradle compiles with a version different from `java -version`. | Java Toolchains configured separately. | Inspect Gradle toolchain and task/compiler logs. |
| CI reports `JAVA_HOME is not defined`. | Step omitted export or uses different shell/profile. | Inspect env in the exact step/process. |
| New terminal works, old daemon fails. | Old process retains earlier JVM/environment. | Inspect process/daemon lifecycle and settings. |
| Windows path with `Program Files` splits. | Missing quotes in CMD/batch. | Quote paths; use PowerShell `& $exe`. |
| `PATH` corrupted after `setx`. | Truncation, expansion, or wrong scope overwrite. | Inspect raw User/Machine values and backups. |
| macOS `java_home -V` sees JDK yet `java` is wrong. | Different `PATH`, shim, or GUI environment. | `command -v`, `java_home -v`, version in actual process. |
| `readlink -f` fails on macOS. | Non-portable GNU option. | Use macOS tools or OS-appropriate logic. |
| Build uses right JDK yet production runtime fails. | Incompatible target release / deployment runtime. | Check bytecode target, runtime deploy, toolchains. |
| `chmod`/`sudo` did not fix Java error. | Fault is executable lookup/toolchain, not permissions. | Diagnose path/version before changing permissions. |

## 58. Lab 1 — Read-Only Inspection of the Current Java Environment

In Bash or a POSIX-compatible shell:

```sh
printf 'Java home: %s\n' "${JAVA_HOME-<unset>}"
printf 'Java command: '
command -v java || printf '<none>\n'
printf 'Javac command: '
command -v javac || printf '<none>\n'
```

In PowerShell on Windows:

```powershell
$env:JAVA_HOME
Get-Command -All java -ErrorAction SilentlyContinue
Get-Command -All javac -ErrorAction SilentlyContinue
```

### Questions

- Is `JAVA_HOME` set?
- Is `java` present while `javac` is missing?
- If multiple matches appear, which JDK does the first match belong to?
- Are the environment variable and shell command resolution consistent?

**No variables need to be changed** to complete this lab.

## 59. Lab 2 — Comparing `PATH` Version vs. `JAVA_HOME` Version

Run only when `JAVA_HOME` points to a verified JDK:

```sh
if [ -n "${JAVA_HOME-}" ] &&
   [ -x "$JAVA_HOME/bin/java" ] &&
   [ -x "$JAVA_HOME/bin/javac" ]; then

    printf '%s\n' 'PATH-selected java:'
    java -version

    printf '%s\n' 'JAVA_HOME-selected java:'
    "$JAVA_HOME/bin/java" -version

    printf '%s\n' 'JAVA_HOME-selected javac:'
    "$JAVA_HOME/bin/javac" -version
else
    printf 'JAVA_HOME is not a usable JDK home\n' >&2
fi
```

### Analysis

- If the two outputs differ, inspect `PATH`, symlinks, and shims.
- If `JAVA_HOME` is invalid, do not fix it with a guessed path.
- If Java version works yet the compiler fails to run, the install may be incomplete, damaged, or lack permissions.
- A project might still intentionally use a separate toolchain.

## 60. Lab 3 — Selecting a JDK for a Child Shell Without Altering the Parent

If the machine has a trusted JDK at `$jdk`:

```sh
jdk='/opt/jdks/jdk-17'

if [ -x "$jdk/bin/java" ] &&
   [ -x "$jdk/bin/javac" ]; then

    printf 'Parent JAVA_HOME=%s\n' "${JAVA_HOME-<unset>}"

    env JAVA_HOME="$jdk" PATH="$jdk/bin:$PATH" \
        sh -c '
            printf "Child JAVA_HOME=%s\n" "$JAVA_HOME"
            command -v java
            java -version
            javac -version
        '

    printf 'Parent after child=%s\n' "${JAVA_HOME-<unset>}"
else
    printf 'Skip: selected JDK does not exist\n'
fi
```

### Conclusions

- The child selects its own JDK.
- The parent retains its original `JAVA_HOME`.
- No `sudo`, symlink edits, Registry edits, or profile edits needed.
- The child runs matching `java`/`javac` when `PATH` and JDK are chosen consistently.

If the JDK does not exist, **skip the lab** instead of downloading/installing into an unauthorized environment.

## 61. Lab 4 — Simulating a `PATH` Conflict via Table Without System Changes

Given a hypothetical environment:

```text
JAVA_HOME=/opt/jdks/jdk-17
PATH=/opt/jdks/jdk-21/bin:/usr/bin:/bin
```

Questions:

1. Which version might `java -version` run?
2. Which version does `"$JAVA_HOME/bin/java" -version` run?
3. If Maven prioritizes `JAVA_HOME`, which version might it run?
4. If Gradle uses toolchain 17, must the compiler be the `PATH` JDK 21?

**Answers:**

1. Potentially JDK 21 if the executable at the start of `PATH` really exists and is not shadowed by an alias/shim.
2. JDK 17 via the explicit path, if the file exists and executes.
3. Potentially JDK 17, depending on the actual Maven launcher.
4. No. Toolchains can select JDK 17 independently per build configuration.

This exercise teaches that **each mechanism answers a different question**, rather than forcing every number to match.

## 62. Lab 5 — Windows Process Scope and Rollback

In Windows PowerShell, if you do not have a test JDK, simply observe:

```powershell
$beforeHome = [Environment]::GetEnvironmentVariable(
    'JAVA_HOME', 'Process'
)

$beforePath = [Environment]::GetEnvironmentVariable(
    'Path', 'Process'
)

[pscustomobject]@{
    JavaHomeSet = $null -ne $beforeHome
    PathSet     = $null -ne $beforePath
    PathLength  = if ($null -eq $beforePath) { 0 } else { $beforePath.Length }
}
```

If a suitable JDK exists and you want to test a temporary switch, use the `try/finally` structure from section 41. **Never run `setx` or edit System Environment Variables** for this lab.

### Conclusion

The goal is understanding **scope** and before/after verification, not creating a new persistent Java configuration.

## 63. Lab 6 — Testing Paths Containing Spaces

If a Windows JDK is installed under `C:\Program Files\...`, test in PowerShell using **the actual real path**:

```powershell
$javaExe = Join-Path $env:JAVA_HOME 'bin\java.exe'

if (Test-Path -LiteralPath $javaExe -PathType Leaf) {
    & $javaExe '-version'
    $rc = $LASTEXITCODE

    Write-Output "Exit code=$rc"
}
else {
    Write-Output 'JAVA_HOME does not point to java.exe'
}
```

Points to note:

- `Join-Path` constructs the path.
- `Test-Path -LiteralPath` avoids wildcard interpretation.
- The `&` operator invokes an executable path even with spaces.
- `-version` is passed as a separate argument.
- `$LASTEXITCODE` should be captured immediately after the native process.

Never use `Invoke-Expression "$javaExe -version"`; that turns a string into PowerShell code, which is unnecessary and risky.

## 64. Lab 7 — Version Manager vs. Hard-Coded `PATH`

A project uses a version manager whose shims sit at the front of `PATH`:

```text
~/.toolmanager/shims:/usr/local/bin:/usr/bin
```

A user runs:

```sh
PATH="/opt/jdks/jdk-21/bin:$PATH"
```

### Questions

- When `java` is resolved, what is the new order?
- If the project has a file selecting JDK 17, will `java` still necessarily use the manager?
- How do you minimize conflict?

**Answer:** JDK 21's `bin` is prepended, so it can shadow the shim. The manager's selection of JDK 17 may stop taking effect for plain `java` invocations. Use the manager's official API/command, or intentionally select a process-local JDK, rather than mixing both selection mechanisms in a profile.

## 65. Lab 8 — Checking JDK in CI/Containers

A shell diagnostic step can use:

```sh
set -u

printf 'JAVA_HOME set: '
if [ -n "${JAVA_HOME-}" ]; then
    printf 'yes\n'
else
    printf 'no\n'
fi

command -v java || printf 'java not found\n'
command -v javac || printf 'javac not found\n'

if command -v java >/dev/null 2>&1; then
    java -version
fi

if command -v javac >/dev/null 2>&1; then
    javac -version
fi
```

In public CI logs, avoid printing internal paths directly if policy forbids it; you can log **major version and status** after verifying.

**Do not treat this lab as a full security/vendor/integrity check.** It only verifies that the job environment has the required commands.

## 66. Self-Check Exercises

### Exercise 1 — `JAVA_HOME`

**Question:** Should `JAVA_HOME` point to the `bin` directory or the JDK root directory?

**Answer:** **The JDK root directory**, so tools can locate `$JAVA_HOME/bin/java` and `$JAVA_HOME/bin/javac`.

### Exercise 2 — `JAVA_HOME` Changed, Yet `java` Did Not

**Question:** Why does exporting `JAVA_HOME` to JDK 21 still leave `java -version` printing 17?

**Answer:** The shell usually selects `java` via **`PATH`/alias/shim**, rather than automatically reading `JAVA_HOME` to switch executables.

### Exercise 3 — `PATH` Order

**Question:** Two JDK `bin` directories are on `PATH`. Does order matter?

**Answer:** Yes. The earlier search directory is typically chosen first unless another precedence mechanism intervenes, though you must verify the actual resolved command.

### Exercise 4 — JRE vs. JDK

**Question:** Does `java -version` succeeding prove a full compiler is installed?

**Answer:** No. You must check `javac` and the JDK home.

### Exercise 5 — Java 8

**Question:** Should you prefer `java -version` or only `java --version` when checking environments that include Java 8?

**Answer:** `java -version` is compatible with Java 8; `--version` was introduced in Java 9+.

### Exercise 6 — `which`

**Question:** Why is `which java` not always a complete answer?

**Answer:** It may not reflect aliases, functions, or the running shell's command lookup logic; `type -a` and `command -v` are usually more accurate.

### Exercise 7 — `javac` Differs from `java`

**Question:** If `java -version` is 21 and `javac -version` is 17, what should you do first?

**Answer:** Trace the **real resolved paths** of both commands, `PATH`/shims/alternatives, and compare against project requirements; do not hastily change machine-wide settings.

### Exercise 8 — Linux Symlink

**Question:** Is `/usr/bin/java` always the actual Java binary?

**Answer:** No. It may be a symlink or `alternatives` link pointing to another JDK.

### Exercise 9 — macOS

**Question:** Which macOS utility lists and selects JDKs by version?

**Answer:** `/usr/libexec/java_home`, e.g., `-V` to inspect or `-v 17` to select a matching installed version.

### Exercise 10 — PowerShell

**Question:** What is the syntax to read `JAVA_HOME` in PowerShell?

**Answer:** `$env:JAVA_HOME`, not `%JAVA_HOME%`.

### Exercise 11 — Executable Path with Spaces

**Question:** How does PowerShell invoke a `java.exe` located under `Program Files`?

**Answer:** Use `& $javaExe '-version'` where `$javaExe` holds the full path.

### Exercise 12 — Windows Scope

**Question:** Does modifying `$env:Path` in PowerShell edit User/Machine `PATH` in the Registry?

**Answer:** No. It modifies only the current **`Process` scope** environment.

### Exercise 13 — `setx`

**Question:** Why avoid `setx PATH "%PATH%;..."`?

**Answer:** It risks **truncating values**, expanding `%VARIABLE%` references, and writing a merged environment back into the wrong scope.

### Exercise 14 — Manager Shim

**Question:** `command -v java` points to a shim. Does that mean Java is not installed?

**Answer:** No. The shim may select a JDK per project/manager; check manager settings and the final target.

### Exercise 15 — Idempotence

**Question:** Why can sourcing `~/.bashrc` repeatedly produce duplicate `PATH` entries?

**Answer:** Each source prepends `JAVA_HOME/bin` again if it does not check whether that exact entry is already present.

### Exercise 16 — `PATH` Substring

**Question:** Is checking for the substring `jdk-21` in `PATH` enough to know `/opt/jdk-21/bin` is present?

**Answer:** No. Compare **exact `PATH` elements**; a substring can match a different JDK or a path with a similar prefix.

### Exercise 17 — Child Environment

**Question:** Does `env JAVA_HOME=... java -version` change `JAVA_HOME` in the parent shell?

**Answer:** No. That environment applies only to the **child process**.

### Exercise 18 — Maven

**Question:** Does `mvn -version` prove every module's compiler toolchain uses that same Java?

**Answer:** No. Maven Toolchains and compiler plugins can choose a separate JDK.

### Exercise 19 — Gradle

**Question:** Can Gradle Java Toolchains choose a different JDK from the Java running the Gradle daemon?

**Answer:** Yes, when the project and tasks/plugins use toolchain configuration.

### Exercise 20 — IDE

**Question:** Why can an IDE run properly while `javac` in the terminal fails or uses the wrong version?

**Answer:** IDEs have their own Project SDK, Gradle JVM, and compiler settings, independent of terminal `PATH`/`JAVA_HOME`.

### Exercise 21 — CI

**Question:** Why doesn't `JAVA_HOME` set in `~/.bashrc` appear in a CI job?

**Answer:** Runners often use non-interactive shells, different users, or skip profiles; declare environment in **job scope**.

### Exercise 22 — Containers

**Question:** Does the host's JDK automatically become the JDK inside a container?

**Answer:** No. Containers have their own filesystem and environment; provision and verify the JDK inside the container.

### Exercise 23 — `java.home`

**Question:** Why doesn't `java.home` always equal the exact `JAVA_HOME` string?

**Answer:** `java.home` reflects the actual runtime/JVM, whereas `JAVA_HOME` is an environment convention; Java 8 vs. Java 9+ directory layouts also differ.

### Exercise 24 — Least-Change

**Question:** Project A needs JDK 17 and Project B needs JDK 21. Should you change machine-wide `PATH` every time you switch projects?

**Answer:** No. Prefer per-project managers/toolchains or process-local environments to avoid disrupting other projects and services.

### Exercise 25 — `source` and `exit`

**Question:** Why shouldn't you `source` a JDK-selection script containing `exit 2` in an interactive terminal?

**Answer:** `source` executes inside the current shell; `exit` can terminate **your active shell session**. Running it as a separate process isolates it.

### Exercise 26 — `PATH` Security

**Question:** Why should you never put an untrusted downloads folder at the front of `PATH` when locating `java`?

**Answer:** A fake `java` file could be selected and executed; verify executables, ownership/permissions, and publisher provenance.

## 67. Checklist Before Changing JDKs

- [ ] Identified **each project's** JDK requirements (version, vendor, architecture)?
- [ ] Distinguished a full JDK from a runtime-only installation?
- [ ] `JAVA_HOME` points to the **JDK root**, not `bin`?
- [ ] Verified both `$JAVA_HOME/bin/java` and `javac` exist?
- [ ] Ran `java -version` and `javac -version` in the **same process**?
- [ ] Used `java -version` syntax when Java 8 support is required?
- [ ] Identified the actual shell in use (Bash/Zsh/CMD/PowerShell)?
- [ ] Checked the real resolved paths of `java` and `javac`?
- [ ] Checked all lookup hits (`type -a` / `Get-Command -All`), not just one `which` line?
- [ ] If symlinks or `alternatives` exist, traced the real target?
- [ ] If a shim manager is present, understood its local/global/shell selection?
- [ ] Avoided manually prepending a JDK ahead of the manager unintentionally?
- [ ] Checked that `JAVA_HOME` does not conflict with `PATH` when tools expect consistency?
- [ ] Avoided duplicate `PATH` entries when profiles are sourced multiple times?
- [ ] Confirmed no untrusted directories, empty entries, or `.` sit in priority positions?
- [ ] Used Process scope or direct JDK paths when switching Java for a single task?
- [ ] On Windows, distinguished `Process`/`User`/`Machine` environments?
- [ ] Avoided `setx PATH "%PATH%;..."`?
- [ ] Backed up raw values, scope, and Registry type plus rollback plan before any persistent edit?
- [ ] On macOS, checked JDKs via `java_home` if using that mechanism?
- [ ] Checked Maven launcher JVM and compiler toolchains separately?
- [ ] Checked Gradle daemon JVM and Java Toolchains separately?
- [ ] Checked IDE Project SDK and Gradle/Maven runner settings?
- [ ] Verified the runtime JVM **where the application deploys**?
- [ ] Verified the CI runner/container actually sees the right Java?
- [ ] Avoided relying on personal profile files in automation?
- [ ] Captured native command exit codes immediately after execution?
- [ ] Avoided printing internal paths or secrets to CI logs?
- [ ] Retained older JDKs needed by other projects instead of removing them prematurely?
- [ ] Verified build tool and plugin compatibility with the chosen JDK?
- [ ] Provided a minimal verification command teammates can re-run?

## 68. References

Depending on the tool and version in use, consult official documentation:

1. [Oracle Java Platform — `java` command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html): Java launcher, version options, and runtime flags.
2. [Oracle Java Platform — `javac` command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/javac.html): Java compiler and `--release`.
3. [Microsoft Learn — `about_Environment_Variables`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_environment_variables): Process/User/Machine environment and PowerShell.
4. [Microsoft Learn — `where`](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/where): file-based command lookup.
5. [Microsoft Learn — `setx`](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/setx): persistent environment and its limits.
6. [Apache Maven — Toolchains Guide](https://maven.apache.org/guides/mini/guide-using-toolchains.html): per-plugin toolchain selection.
7. [Gradle User Manual — Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html): Java compilation/test toolchains.
8. [Gradle User Manual — Build Environment](https://docs.gradle.org/current/userguide/build_environment.html): Gradle JVM/build environment settings.
9. [SDKMAN! documentation](https://sdkman.io/usage): managing SDKs/JDKs per session.
10. [jenv documentation](https://www.jenv.be/): Java version management via shims.
11. [asdf documentation](https://asdf-vm.com/): plugin/version selection.
12. [mise documentation](https://mise.jdx.dev/): managing tool versions/environments.
13. [GNU Bash Manual — Command Search and Execution](https://www.gnu.org/software/bash/manual/): command lookup, hash table, and startup behavior.

**Scope limitations:** JDK directory layouts, version manager options, Gradle/Maven toolchain behavior, and default paths vary across versions, distributions, and OSes. Never copy example paths verbatim; verify every command against **actually installed JDKs**, build tools, and granted permissions.

## 69. Summary

**`JAVA_HOME` and `PATH` serve two different purposes.** `JAVA_HOME` is typically a **convention pointing to the JDK root** so tools like Maven, Gradle, or scripts can locate Java; `PATH` governs how the shell locates `java`, `javac`, and commands by name. Consequently, changing `JAVA_HOME` does not guarantee changing `java -version`, and changing `PATH` does not guarantee an IDE or compiler toolchain switches with it.

To determine which JDK is actually in use, **inspect all three layers**: the `JAVA_HOME` value, the real `java`/`javac` executables resolved by the shell, and **the JDK selected by the specific build tool, IDE, or task**. On Linux inspect symlinks/alternatives; on macOS use `java_home`; on Windows check `where.exe`, `Get-Command`, `PATHEXT`, `Process`/`User`/`Machine` scopes, and any wrappers/shims present. Never infer from a single version string that the entire system agrees on one JDK.

In automation, prefer **explicit JDK paths, process-scoped environments, or per-project/toolchain configurations** instead of machine-wide `PATH` edits. Verify that `java` and `javac` match expected versions, avoid duplicate `PATH` entries or untrusted directories, and verify the environment directly inside the **CI runner, container, or service** performing the work. When multiple projects require different JDKs, clarity, reproducibility, and minimal-privilege changes matter far more than trying to enforce a single global "default Java" everywhere.
