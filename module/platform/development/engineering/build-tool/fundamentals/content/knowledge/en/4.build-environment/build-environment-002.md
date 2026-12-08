# JAVA_HOME, PATH, and How to Determine the Actual JDK Being Used

A computer can have multiple Java versions installed at the same time: JDK 17 for an older project, JDK 21 for a newer project, or a JDK provided by an IDE or version manager. Therefore, asking "is Java installed on this machine?" is not enough to determine which JDK a build will use. You need to know where the shell finds Java commands, where the `JAVA_HOME` environment variable points, and whether the build tool or IDE has its own JDK selection.

The two most common components are `JAVA_HOME` and `PATH`. They are related but play two different roles: `JAVA_HOME` specifies a JDK directory that many tools can use; `PATH` helps the operating system find programs when a user types a command name such as `java` or `javac`. Understanding how these two variables work together helps determine the exact JDK being used by the terminal, Maven, Gradle, IDEs, and CI.

## 1. Distinguishing JDK, Java Runtime, and Java Commands

**JDK (Java Development Kit)** is the toolkit for Java development. A modern JDK typically includes the JVM and tools such as:

- `java`: launches Java applications.
- `javac`: compiles `.java` source code into `.class` bytecode.
- `jar`: creates and manipulates JAR files.
- `javadoc`: generates API documentation from source code.
- Other diagnostic and development tools.

The JVM (Java Virtual Machine) executes Java bytecode. The `java` command is a launcher to start the JVM; the `java` command itself is not a compiler. To compile Java source code using the standard command-line toolset, `javac` from a compatible JDK is required.

Today, a JDK usually provides the full runtime environment along with development tools. Therefore, in build environments, the common configuration is to point `JAVA_HOME` to the root directory of the JDK.

Example of a JDK on Windows:

```text
C:\Program Files\Eclipse Adoptium\jdk-21.0.5.11-hotspot\
├── bin\
│   ├── java.exe
│   ├── javac.exe
│   └── jar.exe
├── conf\
├── include\
├── jmods\
└── lib\
```

With this structure, `JAVA_HOME` must point to `jdk-21.0.5.11-hotspot`, i.e., the directory containing `bin`, `conf`, `include`, and `lib`. It must not point directly to the `bin` directory.

## 2. What Is JAVA_HOME?

`JAVA_HOME` is an environment variable commonly used by Java tools to locate the JDK installation directory. Maven, Gradle Wrapper, application servers, build scripts, and many other tools can read this variable to find the Java toolset.

Example on Windows:

```text
JAVA_HOME=C:\Program Files\Eclipse Adoptium\jdk-21.0.5.11-hotspot
```

On Linux:

```text
JAVA_HOME=/usr/lib/jvm/temurin-21-jdk
```

On macOS, the path may reside inside a vendor's JDK installation directory or be determined using the system utility `java_home`.

`JAVA_HOME` is a convention understood by many Java tools; it is not a mandatory variable required by the JVM itself in all cases. If the `java` command is already in `PATH`, you can run `java` even if `JAVA_HOME` is not set. However, some launchers or build tools require or prefer `JAVA_HOME`, so build environments should generally declare this variable explicitly.

### Where Must JAVA_HOME Point?

The correct value is the JDK root directory:

```text
JAVA_HOME=C:\Java\jdk-21
```

A common mistake is pointing directly to the `bin` directory:

```text
JAVA_HOME=C:\Java\jdk-21\bin
```

Many tools automatically append `bin\java.exe`, `bin\javac.exe`, or other tool paths to `JAVA_HOME`. If the variable already contains `bin`, the tool may mistakenly look for `bin\bin\java.exe` and fail to start.

You do not need to put quotation marks around the value stored in the environment variable. Spaces in paths are handled when tools use the variable. Example:

```text
C:\Program Files\Java\jdk-21
```

## 3. What Is PATH and How the Operating System Finds Commands

`PATH` is an environment variable containing a list of directories that the shell or operating system searches when a user enters a program name without a full path.

For example, when typing:

```powershell
java -version
```

the shell must find the `java` executable in the directories listed in `PATH`. On Windows, directories are usually separated by semicolons (`;`). On Linux and macOS, directories are separated by colons (`:`).

A `PATH` on Windows might contain:

```text
C:\Java\jdk-21\bin;
C:\Windows\System32;
C:\Windows;
```

When `C:\Java\jdk-21\bin` appears before directories containing other Java installations, the `java` command is usually found in JDK 21 first. If multiple directories contain `java.exe`, the search order can determine which version is run.

### Relationship Between JAVA_HOME and PATH

The two variables are commonly configured together:

```text
JAVA_HOME = C:\Java\jdk-21
PATH      = %JAVA_HOME%\bin;...
```

`JAVA_HOME` identifies the JDK directory. `PATH` includes the JDK's `bin` directory so the shell can locate Java commands by their short names.

The two variables do not always point to the same JDK. For example:

```text
JAVA_HOME = C:\Java\jdk-21
PATH      = C:\Java\jdk-17\bin;...
```

In this situation, the shell may run `java.exe` from JDK 17 because the JDK 17 directory comes first in `PATH`, while a tool reading `JAVA_HOME` may pick JDK 21. Therefore, checking only one of the two variables is not enough to conclude which version the entire environment is using.

## 4. How to Check on Windows

The examples below use PowerShell. If you are using Command Prompt (`cmd.exe`), the syntax for reading environment variables differs.

### Step 1: Check JAVA_HOME

```powershell
$env:JAVA_HOME
```

This prints the value of `JAVA_HOME` in the current PowerShell process. If the output is empty, the variable is not set in this shell's environment.

You can check whether the directory exists and contains Java commands:

```powershell
if ([string]::IsNullOrWhiteSpace($env:JAVA_HOME)) {
    Write-Output 'JAVA_HOME is not set'
} else {
    Test-Path $env:JAVA_HOME
    Test-Path (Join-Path $env:JAVA_HOME 'bin\java.exe')
    Test-Path (Join-Path $env:JAVA_HOME 'bin\javac.exe')
}
```

A `True` result for both executable paths indicates that the pointed directory contains both the corresponding launcher and compiler.

### Step 2: View Directories in PATH

```powershell
$env:Path -split ';'
```

This splits `PATH` into individual directories for readability. Look for entries containing `Java`, `jdk`, `jre`, `bin` folders, or paths from a Java version manager.

### Step 3: Find Which java Command PowerShell Will Call

```powershell
Get-Command java -All
Get-Command javac -All
```

`Get-Command` shows where PowerShell resolves commands with that name. Depending on configuration, results may include executables, aliases, functions, or shims created by a version manager.

To see the executables found using Windows' search mechanism, use `where.exe`:

```powershell
where.exe java
where.exe javac
```

`where.exe` may return multiple paths. The first path is usually the candidate chosen when calling the command by short name in that environment. If the output contains directories from multiple JDKs, review the order of `PATH` and the configuration of the running tool.

### Step 4: Check Runtime and Compiler Versions

```powershell
java -version
javac -version
```

These two commands check the versions of `java` and `javac` found by the shell. If `java` runs but `javac` is not recognized, `PATH` may point to a runtime without a compiler, or the JDK directory may not have been added properly.

To directly check the JDK specified by `JAVA_HOME`, invoke the executable by its full path:

```powershell
& "$env:JAVA_HOME\bin\java.exe" -version
& "$env:JAVA_HOME\bin\javac.exe" -version
```

This bypasses searching for `java` or `javac` in `PATH`, allowing you to compare the JDK at `JAVA_HOME` with the JDK invoked by the shell.

### Equivalent Syntax in Command Prompt

```bat
echo %JAVA_HOME%
echo %PATH%
where java
where javac
java -version
javac -version
```

In Command Prompt, `where` is the command to find executables. In PowerShell, the name `where` is usually an alias for `Where-Object`, so write `where.exe` explicitly when invoking the Windows utility.

## 5. How to Check on Linux and macOS

In POSIX-style shells like Bash or Zsh, you can inspect variables and commands as follows:

```bash
printf '%s\n' "$JAVA_HOME"
printf '%s\n' "$PATH"
command -v java
command -v javac
type -a java
type -a javac
java -version
javac -version
```

`command -v` shows what path or object the shell resolves the command name to. `type -a` lists all found resolutions, which is useful when there are multiple JDKs or a shim precedes the real executable.

On Linux, `PATH` is usually separated by `:`. You can print each directory on a separate line with:

```bash
printf '%s\n' "$PATH" | tr ':' '\n'
```

On macOS, the `/usr/libexec/java_home` utility can list JDKs recognized by the system:

```bash
/usr/libexec/java_home -V
/usr/libexec/java_home -v 21
```

The second command returns a JDK path matching version 21 if installed and recognized by the system. You can use this result to set `JAVA_HOME` in the current shell session:

```bash
export JAVA_HOME="$(/usr/libexec/java_home -v 21)"
export PATH="$JAVA_HOME/bin:$PATH"
```

## 6. Setting JAVA_HOME and PATH

### Temporary Setup in PowerShell

To test a JDK in the current PowerShell window:

```powershell
$env:JAVA_HOME = 'C:\Java\jdk-21'
$env:Path = "$env:JAVA_HOME\bin;$env:Path"

java -version
javac -version
```

`$env:` assignments only modify the environment of the current PowerShell process and child processes launched from it. They do not automatically update persistent environment variables for the Windows account.

### Temporary Setup in Command Prompt

```bat
set "JAVA_HOME=C:\Java\jdk-21"
set "PATH=%JAVA_HOME%\bin;%PATH%"

java -version
javac -version
```

The `set` command only changes the environment of the current Command Prompt window and its child processes.

### Temporary Setup on Linux

```bash
export JAVA_HOME=/opt/jdk-21
export PATH="$JAVA_HOME/bin:$PATH"

java -version
javac -version
```

### Saving Persistent Configuration

On Windows, you can open Environment Variables in System Properties, add `JAVA_HOME` at the User or System scope, and then add `%JAVA_HOME%\bin` to the corresponding `Path`. Choose User scope if only the current account needs that JDK; choose System scope when the machine needs a shared configuration and you have appropriate administrative privileges.

On Linux or macOS, configuration is typically placed in the appropriate shell initialization file, such as `~/.bashrc`, `~/.bash_profile`, or `~/.zshrc`, depending on the shell and login method. Example:

```bash
export JAVA_HOME=/opt/jdk-21
export PATH="$JAVA_HOME/bin:$PATH"
```

After changing persistent configuration, open a new terminal or reload the corresponding configuration file. Each process only inherits its environment at the time it is launched; already-open terminals or IDEs may still hold old values.

## 7. Why Does Java Still Run the Old Version After Changing JAVA_HOME?

This is a common situation when multiple JDKs are installed on a machine. Several causes must be distinguished:

**PATH still prioritizes the old JDK.** `JAVA_HOME` was changed to JDK 21, but `C:\Java\jdk-17\bin` still precedes `%JAVA_HOME%\bin` in `PATH`. When typing `java`, the shell still finds JDK 17 first.

**The terminal has not picked up the new environment.** A terminal opened before updating environment variables can continue to hold the old copy of `PATH` and `JAVA_HOME`. Open a new terminal and check again.

**The IDE was already launched earlier.** An IDE is a separate process and usually retains the environment inherited at startup. Close and reopen the IDE if you want it to pick up the new environment; also check the JDK configured directly inside the IDE.

**The tool uses its own configuration.** Gradle, Maven, an IDE, or a script may select a JDK from another setting. In that case, changing `JAVA_HOME` in the terminal may not change the JVM or compiler the tool uses.

**The Java command is provided by a shim or version manager.** Tools like SDKMAN, jenv, asdf, or Windows JDK managers may place a shim into `PATH`. The shim selects a JDK according to its own configuration. Output from `command -v`, `type -a`, `Get-Command`, or `where.exe` helps identify this situation.

## 8. Determining the JDK Gradle Actually Uses

When working with Gradle, distinguish at least three choices:

1. **JDK running the Gradle client:** the JVM used to launch the Gradle Wrapper or the `gradle` command.
2. **JDK running the Gradle daemon:** the JVM performing most of the build work. It can be affected by Gradle configuration such as `org.gradle.java.home`, daemon JVM settings, or IDE settings.
3. **JDK toolchain:** the JDK used by compilation, testing, or application-running tasks when the project declares a Java toolchain. The toolchain can differ from the JDK running Gradle.

### Checking the JVM Running Gradle

On Windows:

```powershell
.\gradlew.bat -version
```

On Linux or macOS:

```bash
./gradlew -version
```

The output shows the Gradle version along with JVM/Java home information related to the launcher and daemon. Read the `Launcher JVM` and `Daemon JVM` lines if your Gradle version displays both. They help identify the JVMs used by the Gradle client and daemon.

If the two values differ, check Gradle configuration and the launch environment. A common source of overrides is the `org.gradle.java.home` property in `gradle.properties`, which may be in the project directory or Gradle User Home. IDEs may also have a separate Gradle JVM setting.

Example configuration in `gradle.properties`:

```properties
org.gradle.java.home=C:/Java/jdk-21
```

The path must point to a JDK directory. This setting tells Gradle which Java home to use for the build/daemon process according to Gradle's mechanism. When checking, inspect both project-level configuration and configuration in Gradle User Home because both can affect the outcome.

### Checking the Toolchain JDK

A project may require a JDK 21 compiler even if the Gradle daemon is running on a different JDK. Example:

```groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}
```

This declaration instructs Gradle to select a Java toolchain with language version 21 for tasks integrated with toolchains. It does not mean the JVM running Gradle automatically changes to JDK 21.

With a Gradle version supporting the toolchain reporting task, you can run:

```powershell
.\gradlew.bat javaToolchains
```

Or:

```bash
./gradlew javaToolchains
```

This task helps inspect the toolchains Gradle detects, their installation locations, and related details. When you need to determine which compiler was chosen for a specific task, compare the `java.toolchain` or `javaCompiler` declaration in the build logic with that task's logs.

### Distinguishing Toolchain from Target Bytecode Version

Settings such as `sourceCompatibility`, `targetCompatibility`, or the `--release` option describe the target language, bytecode, or API level that compilation must adhere to. They do not themselves determine the JVM used to run Gradle, nor do they necessarily pick a specific installed JDK.

For example, a build can run Gradle on JDK 21, use a JDK 21 compiler toolchain, yet request Java 17-compatible output with an appropriate release setting. These are three separate decisions: the JVM running the build, the selected compiler, and the Java platform the product targets.

## 9. Determining the JDK Maven Actually Uses

To see which Java Maven is running with, use:

```powershell
mvn -version
```

Or on Linux/macOS:

```bash
mvn -version
```

The output typically displays the Maven version, Java version, Java vendor, and `Java home`. This is essential information for knowing which JVM is running the Maven process.

If using the Maven Wrapper, you can run:

```powershell
.\mvnw.cmd -version
```

or:

```bash
./mvnw -version
```

The Wrapper pins the Maven version for the project, but Maven itself still needs a JDK to run. Therefore, the Wrapper does not mean the project bundles its own JDK.

### Maven Toolchains

Maven also has a Toolchains mechanism so that a plugin such as Maven Compiler Plugin can use a separately selected JDK. When this configuration is used, the JDK running Maven and the JDK used for compilation can differ.

Toolchain details can be declared in `~/.m2/toolchains.xml`, after which the project or plugin selects a matching toolchain. Therefore, `mvn -version` confirms the Java home of the Maven process, but is not enough to prove the compiler plugin is using the same JDK if the project configures Toolchains.

When investigating, inspect:

- Output of `mvn -version` to know the JVM running Maven.
- Configuration in `~/.m2/toolchains.xml` if the project uses Maven Toolchains.
- Maven Compiler Plugin configuration and execution logs when needing to confirm the selected compiler.

## 10. IDEs May Use a Different JDK Than the Terminal

IDEs often have multiple independent Java selections. A project may simultaneously have:

- **Project SDK/JDK:** the JDK the IDE uses to analyze source code and support the project.
- **JDK running Maven or Gradle:** the JVM used when the IDE launches the build tool.
- **Compiler/toolchain JDK:** the JDK selected to compile source code.
- **Run configuration JRE/JDK:** the Java executable used when running a specific application or test configuration.

For example, IntelliJ IDEA has separate Project SDK and Gradle JVM settings. Project SDK is the project's selection inside the IDE; Gradle JVM is the selection for the Gradle process launched by the IDE. Choosing JDK 21 in one place does not automatically guarantee all other settings also use JDK 21.

VS Code and other IDEs can also store separate runtime or build tool selections in workspace settings, user settings, or extension configurations. When the integrated terminal shows one version while the IDE's Build/Run button uses another, check the corresponding IDE and build tool settings.

## 11. CI and Automated Execution Environments

On CI, do not infer the JDK being used solely from a developer machine. Each job runs in its own environment, which may be a runner machine, container, or preconfigured image.

Sources that determine the JDK on CI commonly include:

- The image/container chosen for the job.
- The pipeline's JDK installation or setup step.
- `JAVA_HOME` and `PATH` provided by the runner.
- The project's Gradle/Maven configuration or Java toolchain.
- A JDK configured explicitly in a startup script.

To diagnose, add read-only commands to the pipeline's logging step:

```bash
echo "JAVA_HOME=$JAVA_HOME"
command -v java
command -v javac
java -version
javac -version
```

If the job uses Gradle or Maven, also print details from the build tool itself:

```bash
./gradlew -version
mvn -version
```

On Windows runners, use the corresponding PowerShell syntax such as `$env:JAVA_HOME`, `Get-Command java -All`, `where.exe java`, and `java -version`.

Logs should be generated in the exact job and step experiencing the issue. A JDK setup step can set variables for subsequent steps but does not change processes that ran earlier. Similarly, a container with its own `JAVA_HOME` does not necessarily use the same JDK as the host machine.

## 12. Diagnostic Process When a Build Uses the Wrong JDK

When a build fails due to the wrong Java version or reports `invalid source release`, `Unsupported class file major version`, missing compiler, or Java not found, inspect each selection layer rather than blindly changing `JAVA_HOME`.

### Step 1: Confirm the Desired JDK

Read the project's requirements: minimum/maximum JDK versions supported by the build tool, declared toolchain version, and target Java version of the product. Do not assume the Java version in `PATH` is the project's requirement.

### Step 2: Check the Shell Environment

On Windows PowerShell:

```powershell
$env:JAVA_HOME
Get-Command java -All
Get-Command javac -All
java -version
javac -version
```

On Linux/macOS:

```bash
printf '%s\n' "$JAVA_HOME"
command -v java
command -v javac
java -version
javac -version
```

Record the actual paths and versions, then compare them with the desired JDK.

### Step 3: Check the Build Tool

For Gradle:

```powershell
.\gradlew.bat -version
```

For Maven:

```powershell
mvn -version
```

Compare the build tool's Java home with the shell check results. If they differ, check environment variables at launch time, `org.gradle.java.home`, the IDE's Gradle JVM, or Maven Toolchains configuration.

### Step 4: Check the Project's Compiler/Toolchain

Look for `java.toolchain`, `javaCompiler`, Maven Toolchains, or corresponding compiler configuration. A build tool can run on JDK A while compiling with JDK B. Identify the exact compiler used by the task.

### Step 5: Check Old Processes and Daemons

If you just changed JDKs, open a new terminal and restart the IDE if needed. Gradle may reuse a daemon that was already running with the previous JVM. You can stop Gradle daemons with:

```powershell
.\gradlew.bat --stop
```

Or:

```bash
./gradlew --stop
```

Then run the `-version` check again. The `--stop` command stops Gradle daemons for the corresponding Gradle version; it does not change JDK configuration. Reconfirm the selected JVM after the daemon restarts.

### Step 6: Re-check from the Exact Place Where the Build Runs

If the error occurs when clicking Build in the IDE, verify using the IDE configuration. If the error occurs only on CI, inspect the CI job logs. Output from a standalone terminal does not prove that the IDE or CI uses the same environment.

## 13. Table Distinguishing JDK Selection Sources

| Component | Role | Common Ways to Check |
|---|---|---|
| `JAVA_HOME` | JDK directory that tools may reference | `$env:JAVA_HOME` or `echo "$JAVA_HOME"` |
| `PATH` | Directory list used to locate commands | `$env:Path -split ';'` or `printf '%s\n' "$PATH"` |
| `java` | Launcher resolved by the shell | `Get-Command java -All`, `command -v java`, `java -version` |
| `javac` | Compiler resolved by the shell | `Get-Command javac -All`, `command -v javac`, `javac -version` |
| Gradle JVM | JVM running Gradle client/daemon | `gradlew -version`, Gradle JVM settings, and `org.gradle.java.home` |
| Gradle toolchain | JDK for toolchain-integrated tasks | `javaToolchains`, `java.toolchain`, task logs |
| Maven JVM | JVM running the Maven process | `mvn -version` |
| Maven toolchain | JDK separately selected by Maven plugins | `~/.m2/toolchains.xml` and plugin configuration |
| IDE SDK/Runtime | JDK selected by the IDE or run configuration | Project SDK, Gradle JVM, Maven runner, Run Configuration |
| CI runtime | Job/container JDK | `JAVA_HOME`, `PATH`, `java -version`, and build tool logs |

No single command always identifies every JDK across all layers. Inspect the exact component performing the work under investigation.

## 14. Practical Example: Machine with JDK 17 and JDK 21

Suppose a Windows machine has two directories:

```text
C:\Java\jdk-17
C:\Java\jdk-21
```

You set:

```text
JAVA_HOME=C:\Java\jdk-21
```

But `PATH` has the order:

```text
C:\Java\jdk-17\bin
%JAVA_HOME%\bin
...
```

When running:

```powershell
java -version
```

the shell may invoke JDK 17 because the JDK 17 directory appears first. Meanwhile, if a launcher prioritizes `JAVA_HOME`, it may launch with JDK 21.

To make the shell environment consistent with `JAVA_HOME`, move `%JAVA_HOME%\bin` ahead of the old JDK directory in `PATH`, or remove the old entry if no longer needed. After updating, open a new terminal and verify again:

```powershell
$env:JAVA_HOME
where.exe java
where.exe javac
java -version
javac -version
```

Next, run `.\gradlew.bat -version` or `mvn -version` to check the build tool. If the project uses a toolchain, also check the toolchain configuration. That way, you can tell which JDK the shell invokes, which JDK the build tool runs on, and which JDK the compiler is selected from.

## 15. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Setting `JAVA_HOME` is enough to change the `java` command version | Shells usually search commands via `PATH`; `PATH` may still prioritize another JDK. |
| `JAVA_HOME` must point to the `bin` directory | Normally it points to the JDK root directory; tools look for executables inside `bin`. |
| `java -version` shows the JDK every tool is using | It only shows the launcher resolved by the current shell; IDEs and build tools can select separate JDKs. |
| Working `java -version` means Java can be compiled | Also check `javac -version` or the compiler toolchain. |
| The JDK running Gradle is always the JDK compiling the project | Java toolchains can select a compiler JDK different from the JVM running Gradle. |
| Maven Wrapper provides a JDK itself | The Wrapper pins the Maven version; the JVM running Maven still comes from the environment or chosen configuration. |
| Changing environment variables updates all open terminals and IDEs | Running processes typically retain the environment received at startup. |
| `targetCompatibility` or `--release` chooses the JDK running the build | They describe output compatibility levels; the build JVM and compiler toolchain are separate choices. |

## 16. Checklist for Identifying the Actual JDK

When documenting a build environment, record the following information:

1. Value of `JAVA_HOME` in the exact terminal or job running the build.
2. Paths resolved by the shell for `java` and `javac`.
3. Output of `java -version` and `javac -version`.
4. Output of `gradlew -version` or `mvn -version` for the exact wrapper/command used.
5. Gradle/Maven toolchain configuration and IDE-selected JDKs, if applicable.
6. CI/container environment, if the error only appears in the pipeline.

When this information is recorded together, you can trace precisely which layer is selecting an unexpected JDK. This is the foundation for resolving Java version-related build errors without confusing the shell environment, the build tool's JVM, and the project's compiler.
