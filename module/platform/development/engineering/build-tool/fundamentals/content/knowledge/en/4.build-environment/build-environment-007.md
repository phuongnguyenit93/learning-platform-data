# Operating System Differences: Paths, Separators, and Execute Permissions

A Java project may be developed on Windows, Linux, and macOS, and then built on developer machines, CI servers, or containers. Java code is usually highly portable, yet build commands, file paths, environment variables, and system permissions are affected by the operating system.

For example, the same project may run via `gradlew.bat` on Windows and `./gradlew` on Linux/macOS. A classpath written correctly on Windows may use the wrong separator when moved to Linux. A script with valid contents may still fail to run if it lacks execute permissions or uses incompatible line endings.

Understanding these differences helps design build scripts that run reliably across multiple machines and diagnose environment errors more accurately. In the Build Environment chapter, pay attention to four problem areas: **path representation**, **separators in path lists**, **invoking programs and environment variables**, and **file permissions**.

## 1. Common Operating System Differences

| Aspect | Windows | Linux | macOS |
|---|---|---|---|
| Common directory separator | `\` | `/` | `/` |
| Item separator in `PATH` and Java classpath | `;` | `:` | `:` |
| Typical absolute path format | `C:\work\app` or UNC | `/home/user/app` | `/Users/user/app` |
| Command to run Gradle Wrapper | `gradlew.bat` | `./gradlew` | `./gradlew` |
| POSIX-style execute permission | Does not use POSIX execute bit as primary mechanism | Yes | Yes |
| Filename case sensitivity | Usually case-insensitive on default volumes | Usually case-sensitive | Usually case-insensitive on default volumes; case-sensitive volumes can be configured |
| File access permissions | Windows ACLs and permissions | Owner/group/other permissions and ACLs depending on config | POSIX permissions, ACLs, and macOS security mechanisms |

The descriptions in the table reflect typical behavior. Windows can run inside WSL or on volumes with different traits; Linux can use case-insensitive filesystems; macOS can be installed on a case-sensitive volume. Do not assume every machine running the same OS has identical filesystem settings.

## 2. File and Directory Paths

### 2.1. Directory Separators

On Windows, paths typically use backslashes:

```text
C:\projects\java-demo\src\main\java
```

On Linux and macOS, paths typically use forward slashes:

```text
/home/user/projects/java-demo/src/main/java
/Users/user/projects/java-demo/src/main/java
```

Windows also accepts `/` in many APIs and tools, but shells and certain native programs have their own rules. Therefore, do not manually concatenate path strings by inserting a fixed `\` or `/` character.

In Java, use `Path` and `Paths` to join path components according to the current filesystem:

```java
import java.nio.file.Path;

Path sourceFile = Path.of(
    "src",
    "main",
    "java",
    "com",
    "example",
    "Application.java"
);

System.out.println(sourceFile);
```

On Windows, the path is displayed with the appropriate separator, usually `\`. On Linux/macOS, the output usually uses `/`. The code does not need to check the OS itself to join segments.

For older Java versions, use `Paths.get(...)`:

```java
Path configFile = java.nio.file.Paths.get(
    "config", "application.yml"
);
```

`Path.of(...)` was added in Java 11. If the project needs Java 8 compatibility, use `Paths.get(...)`.

### 2.2. Relative and Absolute Paths

An absolute path describes a location from the filesystem root or an OS-identified root. Example:

```text
Windows: C:\work\java-demo\config\application.yml
Linux:   /home/user/work/java-demo/config/application.yml
macOS:   /Users/user/work/java-demo/config/application.yml
```

A relative path is interpreted from some base directory, usually the process's **working directory**. Example:

```text
config/application.yml
```

If the program runs from the project root directory, that path may point to `java-demo/config/application.yml`. If the process is launched from a different directory, the same string may point to another location or not exist.

In Java, the current working directory can be observed with:

```java
System.out.println(System.getProperty("user.dir"));
```

`user.dir` reflects the process's working directory. Relative paths are not automatically calculated from the `.java` file location, the class file location, or the class package.

With NIO, you can convert a relative path into an absolute path based on the working directory:

```java
Path relative = Path.of("config", "application.yml");
Path absolute = relative.toAbsolutePath().normalize();

System.out.println("Working directory: " + System.getProperty("user.dir"));
System.out.println("Config path: " + absolute);
```

`normalize()` removes redundant elements such as `.` and certain `..` pairs according to path rules. It does not necessarily access the filesystem or confirm the file actually exists. To verify existence, use `Files.exists(...)`, `Files.isRegularFile(...)`, or read the file and handle exceptions.

### 2.3. Joining and Resolving Paths with `resolve`

Join components using the path API instead of string concatenation:

```java
Path projectRoot = Path.of("workspace", "java-demo");
Path sourceRoot = projectRoot.resolve("src").resolve("main");
Path sourceFile = sourceRoot.resolve(Path.of("java", "com", "example", "App.java"));

System.out.println(sourceFile);
```

`resolve(...)` creates a child path from the current path. If the argument passed in is an absolute path, it can replace the base path in the result. Therefore, when handling user input, verify whether the path stays within the allowed area; do not assume `resolve` automatically guarantees the child path remains inside the root directory.

If you need to verify that a normalized path lies inside a root directory, compare using `startsWith` on `Path`:

```java
Path root = Path.of("uploads").toAbsolutePath().normalize();
Path candidate = root.resolve("reports", "daily.txt").normalize();

if (!candidate.startsWith(root)) {
    throw new IllegalArgumentException("Path is outside the allowed directory");
}
```

This checks the normalized path structure. In situations involving symlinks or concurrent filesystem changes, also consider resolving the real path with `toRealPath()` and handling corresponding access issues.

### 2.4. Path Separators in Java

Java provides constants for the default filesystem's separators:

```java
System.out.println(java.io.File.separator);
System.out.println(java.io.File.separatorChar);
```

Typically:

| API | Windows | Linux/macOS | Meaning |
|---|---|---|---|
| `File.separator` | `\` | `/` | Directory separator |
| `File.pathSeparator` | `;` | `:` | Item separator in a path list |

In Java code, prefer `Path` instead of manually building strings with `File.separator`. Those two constants are useful when interfacing with APIs or formats requiring path strings.

## 3. Distinguishing Types of Separators

A common mistake is confusing the directory separator with the item separator in a list of paths. These are two different concepts.

### 3.1. Directory Separator

The directory separator joins components within a single path:

```text
Windows: C:\app\lib\example.jar
Linux:   /opt/app/lib/example.jar
```

### 3.2. Path-List Separator

An environment variable or classpath option can contain multiple directories and JARs. Items in the list are separated according to OS rules:

```text
Windows PATH: C:\Java\jdk\bin;C:\tools\gradle\bin
Linux PATH:   /usr/lib/jvm/java/bin:/usr/local/bin
macOS PATH:   /Library/Java/JavaVirtualMachines/.../bin:/usr/bin
```

With the Java launcher, the classpath also uses the corresponding separation rule:

```powershell
# Windows PowerShell or Command Prompt
java -cp "build/classes/java/main;lib/*" com.example.App
```

```bash
# Linux/macOS
java -cp "build/classes/java/main:lib/*" com.example.App
```

In Java, `File.pathSeparator` returns the appropriate separator if you need to build a classpath list yourself. However, in applications and build scripts, use `FileCollection`, `Path`, `ProcessBuilder`, or dedicated APIs instead of manually concatenating classpath strings whenever possible.

### 3.3. URLs and URIs Are Not Filesystem Paths

URLs/URIs generally use `/` as a separator per their syntax, even when the application runs on Windows:

```text
https://example.com/api/v1/orders
```

Do not convert a URL into a filesystem path by replacing `/` with `\`. Conversely, do not use `File` or `Path` to handle URLs as if they were local files. Java has separate APIs for URIs, URLs, and filesystems.

## 4. Environment Variables and Invoking Commands

### 4.1. Syntax for Accessing Environment Variables by Shell

Environment variable names like `JAVA_HOME`, `PATH`, and `GRADLE_USER_HOME` are familiar, but the syntax to read and assign them depends on the shell.

| Operation | Windows PowerShell | Windows CMD | Linux/macOS shell (bash/zsh) |
|---|---|---|---|
| Read `JAVA_HOME` | `$env:JAVA_HOME` | `%JAVA_HOME%` | `$JAVA_HOME` |
| Set for current session | `$env:JAVA_HOME = 'C:\Java\jdk-21'` | `set JAVA_HOME=C:\Java\jdk-21` | `export JAVA_HOME=/opt/jdk-21` |
| Append to `PATH` | `$env:PATH += ';C:\tools\bin'` | `set PATH=%PATH%;C:\tools\bin` | `export PATH="$PATH:/opt/tools/bin"` |

The assignment commands above illustrate only the current shell session. How persistent environment variables are configured depends on the OS, account, and development environment. When running in CI, configure variables via the CI platform's environment/secret mechanism.

Environment variable names on Unix are usually case-sensitive. `JAVA_HOME` and `java_home` can be two separate variables. Windows normally treats environment variable names case-insensitively. For compatibility, follow standard casing conventions such as `JAVA_HOME`.

### 4.2. Working Directory When Running Builds

Gradle and Maven typically resolve relative paths in a build against the project directory or working directory depending on the API used. For commands running programs, the process's working directory can also affect locating config files, logs, and data.

For example, the following two commands can produce different results if run from different directories:

```bash
java -cp build/classes/java/main com.example.App
```

```bash
java -cp ../java-demo/build/classes/java/main com.example.App
```

When diagnosing, record the current directory (`pwd` on Linux/macOS/Git Bash; `Get-Location` in PowerShell; `cd` in CMD) and the actual paths the program uses.

### 4.3. Spaces and Special Characters in Paths

Paths can contain spaces:

```text
C:\Users\Nguyen Van A\projects\java-demo
/home/nguyen van a/projects/java-demo
```

When passing paths through a shell, enclose them in appropriate quotes:

```powershell
Set-Location "C:\Users\Nguyen Van A\projects\java-demo"
```

```bash
cd "/home/nguyen van a/projects/java-demo"
```

In scripts, distinguish quotes used to group an argument from quotes that are part of the value. Do not assemble a large shell command string from untrusted input.

With Java `ProcessBuilder`, pass each command component as a separate list element to avoid having to shell-escape strings manually:

```java
import java.nio.file.Path;
import java.util.List;

Path input = Path.of("data files", "orders.json").toAbsolutePath();

List<String> command = List.of(
    "java",
    "-version"
);

Process process = new ProcessBuilder(command)
    .directory(Path.of(".").toAbsolutePath().toFile())
    .inheritIO()
    .start();

int exitCode = process.waitFor();
System.out.println("Exit code: " + exitCode);
```

This example illustrates passing an argument list and working directory; the `input` variable merely shows how to represent a path containing spaces and has not been included in the command. When invoking an external tool, pick the right executable for the OS, check the exit code, and handle launch errors.

`ProcessBuilder` does not automatically open a shell to interpret `*`, pipes (`|`), redirections (`>`), or shell variables. If those features are truly needed, invoke the appropriate shell and handle quoting/escaping for that shell. Avoid relying on a shell unnecessarily because syntax and behavior are inconsistent across operating systems.

## 5. Running Gradle Wrapper and Maven Wrapper

Wrappers ensure the project uses the build tool version declared in the repository. How wrappers are invoked differs between Windows and Unix-like operating systems.

### 5.1. Gradle Wrapper

Wrapper files typically look like:

```text
gradlew
gradlew.bat
gradle/wrapper/gradle-wrapper.jar
gradle/wrapper/gradle-wrapper.properties
```

On Linux and macOS:

```bash
./gradlew clean build
```

On Windows PowerShell:

```powershell
.\gradlew.bat clean build
```

On Windows CMD:

```bat
gradlew.bat clean build
```

`gradlew` is the script for Unix-like shells; `gradlew.bat` is the batch script for Windows. Both read wrapper configuration to download and use the project's Gradle version if not yet cached.

### 5.2. Execute Permission on `gradlew`

On Linux/macOS, a script file needs execute permission to be invoked directly as `./gradlew`. If this permission is missing, the shell may report `Permission denied`.

Permission can be granted with:

```bash
chmod +x gradlew
```

Then check:

```bash
ls -l gradlew
```

The output normally contains the letter `x` in the permission bits, e.g., `-rwxr-xr-x`. The file's execute bit should also be saved properly in Git so checkouts on Linux/macOS retain the ability to run the wrapper.

On Windows, `gradlew.bat` is usually run via CMD or PowerShell so it does not require a POSIX execute bit. When using Git Bash or WSL, distinguish whether you are invoking the wrapper from the Windows filesystem or that Unix environment's filesystem.

### 5.3. Maven Wrapper

Maven Wrapper is organized similarly:

```text
mvnw
mvnw.cmd
.mvn/wrapper/
```

On Linux/macOS:

```bash
./mvnw clean verify
```

On Windows PowerShell:

```powershell
.\mvnw.cmd clean verify
```

On Windows CMD:

```bat
mvnw.cmd clean verify
```

If `mvnw` does not run on Linux/macOS, check execute permissions, line endings, and the shebang line at the top of the script. If `mvnw.cmd` does not run on Windows, check the filename, working directory, and errors from the batch script.

## 6. File and Directory Permissions

### 6.1. POSIX Permissions on Linux and macOS

Unix-like operating systems typically represent basic permissions in three groups:

- **Owner:** the file's owner.
- **Group:** the group owning the file.
- **Others:** all remaining users.

Each group can have read (`r`), write (`w`), and execute (`x`) permissions. Example:

```text
-rwxr-xr-x  gradlew
drwxr-xr-x  src
-rw-r--r--  build.gradle
```

For regular files:

- `r`: read file contents.
- `w`: modify file contents.
- `x`: execute the file if format and environment allow.

For directories:

- `r`: list item names inside, if other permissions also allow access.
- `w`: create, delete, or rename items inside when directory permissions and related conditions allow.
- `x`: traverse/access the directory (search/traverse) to resolve paths inside it.

The `x` permission on a directory does not mean running the directory like a program. It allows a process to traverse the directory to reach child items.

Some commands to inspect and modify permissions:

```bash
ls -l gradlew
chmod +x gradlew
chmod u+x scripts/build.sh
```

`chmod +x` adds execute permission as applied to the current permission groups. To set exact permissions, numeric forms like `chmod 755 gradlew` can be used, but consider security policies and desired permissions rather than granting broad permissions to every file by default.

### 6.2. Permissions on Windows

Windows usually manages permissions using Access Control Lists (ACLs), tied to users and groups. A process may be allowed to read but not write to a directory, or lack permission to modify a file even though files do not use POSIX execute bits.

Errors can occur when:

- The current account lacks write permission to the project directory or cache directory.
- A file is held open by another process in a way that blocks modification/deletion.
- Security software or organizational policy blocks running executables.
- A build is run under a different account than the one that created the output directory.

PowerShell can inspect ACLs with `Get-Acl`:

```powershell
Get-Acl .\build | Format-List
```

Do not default to running the entire build as Administrator or root just to bypass permission errors. Identify the exact directory and account lacking permission, then fix permissions within the necessary scope.

### 6.3. Write Permissions for Build and Cache Directories

Build tools typically need write access to:

- Gradle's `build/` or Maven's `target/` directory.
- Gradle/Maven cache directories in the user's profile.
- The operating system's temporary directory.
- Custom output directories configured in the project.

If a build runs inside a container or CI, the user inside the container may differ from the owner of a directory mounted from the host. In that case, a build that runs fine on a developer machine can fail in the container due to missing write permissions.

Run builds under an account with appropriate permissions on the workspace and caches. Avoid generating outputs as root and then continuing builds as a normal user, because root-owned files can cause failures in subsequent steps.

## 7. The Executable Bit and Git

On POSIX operating systems, Git can store the basic executable state of a file in the index. When viewing mode changes, you may see:

```text
100644 -> 100755
```

Here `100644` is a regular file without the executable bit; `100755` is a regular file with the executable bit. Thus, a permission change on `gradlew` can be an important change even if the script contents did not change.

Check Git status:

```bash
git ls-files --stage gradlew
git diff --summary
```

To update the executable bit in the Git index:

```bash
git update-index --chmod=+x gradlew
```

Then inspect the diff and commit the change along with appropriate edits. On Windows, Git may not reflect every host filesystem permission difference; the `core.filemode` setting affects how Git detects mode changes. Do not toggle this setting arbitrarily without understanding its impact in your working environment.

For scripts that need to run directly on Linux/macOS, the repository should store the proper executable bit. If this bit is lost, users may have to run `chmod +x` after every checkout, or fail to run the wrapper following standard instructions.

## 8. Line Endings and Encoding

### 8.1. LF and CRLF

Two common line ending styles:

- **LF (`\n`):** common on Linux and macOS.
- **CRLF (`\r\n`):** common on Windows.

Most modern editors can read both, but shell scripts on Linux/macOS can fail if given inappropriate CRLF line endings. For example, a `#!/bin/sh` shebang may be interpreted with a trailing `\r` character, leading to `bad interpreter` or interpreter-not-found errors.

Line endings can be checked with an editor or appropriate tool. On Linux, `file gradlew` can provide format information; not every tool version displays identical details.

### 8.2. Standardizing with `.gitattributes`

A repository can specify line endings via `.gitattributes`, for example:

```gitattributes
* text=auto
*.sh text eol=lf
gradlew text eol=lf
*.bat text eol=crlf
*.cmd text eol=crlf
```

These rules tell Git to treat files as text and check out shell scripts with LF and batch scripts with CRLF. Projects can adjust rules based on file types and tools used. After modifying `.gitattributes`, inspect the diff because Git may re-normalize contents across many files.

`core.autocrlf` is a common Git setting on Windows, but `.gitattributes` lets the repository state the policy per file type explicitly. Do not rely solely on each developer's personal configuration to ensure shell scripts always have the right line endings.

### 8.3. Encoding and Unicode

Directory or file names can contain Unicode characters. Operating systems, filesystems, and tools may handle/normalize names differently. To reduce errors when switching environments, prefer stable source file and directory names, avoiding names that differ only in Unicode representation or letter case.

For text contents of a Java project, standardize on an encoding—usually UTF-8—and configure compilers/build tools accordingly when needed. File content encoding is a separate issue from how the filesystem represents file names.

## 9. Case Sensitivity and File Names

Linux typically treats file names as case-sensitive:

```text
Application.java
application.java
```

Those two names can be two separate files. On default Windows volumes and most default macOS volumes, they are usually treated as the same name. Consequently, code may build on Windows yet fail on Linux if imports, packages, or paths have mismatched casing.

For example, the actual file is:

```text
src/main/java/com/example/OrderService.java
```

Yet a configuration references:

```text
src/main/java/com/example/orderservice.java
```

A Windows machine may still find the file in some cases, whereas Linux reports it does not exist. Keep file names, package names, and paths consistent.

When renaming a file differing only in case on a case-insensitive filesystem, Git or the IDE sometimes fails to recognize the change as intended. You can rename via an intermediate name:

```bash
git mv OrderService.java OrderService.tmp
git mv OrderService.tmp orderService.java
```

Then check `git status` and the diff to ensure Git recorded the final name properly.

On Windows, certain characters are disallowed in file names, and there are reserved device names such as `CON`, `PRN`, `AUX`, `NUL`, `COM1`, or `LPT1`. Names ending with a period or space can also cause issues. Repositories intended for multiple operating systems should avoid such special names.

## 10. Long Paths, Drives, and Symbolic Links

Windows can use paths starting with a drive letter such as `C:\`, UNC network paths such as `\\server\share\folder`, or special namespace forms. Long path support depends on the Windows version, system configuration, and individual application capabilities. An older tool may hit limits even when the filesystem or newer APIs support longer paths.

Linux and macOS usually have a single directory tree starting at `/`; devices, volumes, and network shares are mounted into this tree. Paths do not use drive letters in the typical Windows manner.

Deeply nested project directories, overly long directory names, or cache directories inside long paths can cause some plugins/tools to fail on Windows. Keeping workspaces at short, readable paths generally reduces risk.

Symbolic links (symlinks) can also affect actual paths. A path that appears inside the workspace may point elsewhere. If a build tool or program needs to determine the physical location, use appropriate APIs such as `Path.toRealPath()` and handle cases where the link does not exist or lacks permissions.

## 11. Writing Portable Build Scripts

### 11.1. Using Gradle's Path APIs

In Gradle, use `layout.projectDirectory`, `layout.buildDirectory`, `file(...)`, or `Directory`/`RegularFile` APIs instead of concatenating OS-specific path strings.

Example:

```groovy
plugins {
    id 'java'
}

def schemaFile = layout.projectDirectory.file('src/main/schema/api.yml')
def generatedDir = layout.buildDirectory.dir('generated/sources/api/main')

tasks.register('inspectSchema') {
    inputs.file(schemaFile)
    outputs.dir(generatedDir)

    doLast {
        println "Schema: ${schemaFile.asFile}"
        println "Generated output: ${generatedDir.get().asFile}"
    }
}
```

Relative paths in the example are supplied in Gradle's standard format; Gradle handles them according to the runtime environment. When performing filesystem operations in a task, retrieve `asFile` or use the corresponding provider API during execution.

### 11.2. Using File Collections Instead of Classpath Strings

Do not build a classpath by manually concatenating strings with `:` or `;` in build scripts. Gradle provides `files(...)`, `fileTree(...)`, and dependency configurations to represent sets of files.

Example:

```groovy
def localLibraries = fileTree('libs') {
    include '*.jar'
}

tasks.register('showLibraries') {
    doLast {
        localLibraries.files.each { library ->
            println library
        }
    }
}
```

When configuring Java dependencies, use `dependencies { implementation(...) }`, `runtimeOnly(...)`, `compileOnly(...)`, or the appropriate configuration rather than assembling classpaths manually. The build tool handles the classpath per platform.

### 11.3. Avoiding Shell Invocations When Unnecessary

A build task can invoke an executable directly via Gradle or Java APIs. If invoked through a shell, syntax may depend on PowerShell, CMD, bash, or zsh. Characters such as `*`, `$`, `|`, `>`, and quotes can be interpreted differently across shells.

When an external tool must be invoked:

1. Select the appropriate executable for the operating system or use the tool's wrapper if available.
2. Pass arguments separately instead of concatenating an arbitrary command line.
3. Specify the working directory if relative paths depend on execution location.
4. Check the exit code and error messages.
5. Declare inputs/outputs so the build tool can manage the task.

### 11.4. Do Not Hard-Code JDK Locations

Avoid assuming the JDK always lives at `C:\Program Files\Java\...` or `/usr/lib/jvm/...`. Installation locations vary by operating system, package manager, IDE, and machine configuration.

Use `JAVA_HOME`, Gradle Java toolchains, or CI JDK setup to select the Java environment. With Gradle, Java toolchains let you declare the desired version without hard-coding per-machine installation paths:

```groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}
```

Gradle can locate a matching JDK on the machine or download a toolchain if allowed by the repository/configuration. Download conditions and JDK sources depend on toolchain resolver configuration and the network environment.

## 12. Inspecting the Environment on Each Operating System

When a build fails, gather information from the exact shell and machine running it.

### 12.1. Windows PowerShell

```powershell
Get-Location
java -version
javac -version
$env:JAVA_HOME
$env:PATH
Get-ChildItem .\gradlew* 
Get-Acl .\build
```

### 12.2. Linux

```bash
pwd
java -version
javac -version
printf '%s\n' "$JAVA_HOME"
printf '%s\n' "$PATH"
ls -l gradlew
file gradlew
```

### 12.3. macOS

```bash
pwd
java -version
javac -version
printf '%s\n' "$JAVA_HOME"
printf '%s\n' "$PATH"
ls -l gradlew
file gradlew
```

These commands inspect the working directory, Java versions, environment variables, and wrapper status. Exact commands may differ if the machine uses a different shell or lacks certain system tools.

## 13. Common Errors and How to Identify Root Causes

| Message or Symptom | Possible Cause | How to Check |
|---|---|---|
| `./gradlew: Permission denied` | Script lacks execute permission or parent directory denies access | `ls -l gradlew`, `chmod +x gradlew`, check directory permissions |
| `bad interpreter: No such file or directory` | Wrong shebang, missing interpreter, or script has incompatible CRLF | `head -1 gradlew`, `file gradlew`, check line endings |
| `gradlew` not recognized on Windows | Calling wrong wrapper or current directory lacks the script | Use `./gradlew` on Unix-like systems or `gradlew.bat` on Windows |
| `The system cannot find the path specified` | Wrong Windows path, wrong working directory, or missing file | `Get-Location`, `Test-Path`, check drive letters and quotes |
| Build works on Windows but fails with missing file on Linux | Case sensitivity mismatch or hard-coded path | Check actual filenames and all references to them |
| `AccessDeniedException` or `Permission denied` writing output | User lacks write permission to build/cache/temp directory | Check owner, ACLs, directory permissions, and user running the build |
| `CreateProcess error=2` | Executable not found or wrong executable path | Check `PATH`, `JAVA_HOME`, executable path, and working directory |
| `CreateProcess error=193` on Windows | Invoked file is not a valid executable or wrong format/architecture | Check file type, `.bat` wrapper vs. binary, and architecture |
| Classpath works on Windows but fails on Linux | Using `;` instead of `:` or vice versa | Check classpath generated by the build tool and shell |
| Filename works on Windows but fails on Linux | Case sensitivity difference | Compare exact letter casing in source and paths |
| Script works on personal machine but fails in CI | Different permissions, shell, line endings, env vars, or working directory | Compare OS image, user, env, and CI commands |

Do not fix every error by immediately changing paths or granting broader permissions. First identify which step failed: the shell could not launch the script, the OS could not find a file, the build tool could not access outputs, or the JVM could not locate a class/dependency.

## 14. Testing Portability in CI

A build succeeding on a developer machine only proves the current configuration works in that environment. To catch OS dependencies, run important tasks across multiple CI environments.

An example test matrix might include:

| Runner | Operating System | Wrapper Command |
|---|---|---|
| Windows runner | Windows | `gradlew.bat clean build` |
| Linux runner | Ubuntu/Linux | `./gradlew clean build` |
| macOS runner | macOS | `./gradlew clean build` |

A real pipeline can use a matrix job to run the same build command on multiple runners. Check common divergence points such as:

- Wrapper scripts have the proper executable bit in Git.
- Script files have appropriate line endings.
- No absolute paths depending on a developer's account or drive letter.
- File names and package names use consistent casing.
- The build tool manages classpaths and file collections instead of hard-coded separator strings.
- Generation and compilation tasks have explicit input/output relationships.
- Builds do not rely on an environment variable present only on a personal machine.
- The CI user has read access to source and write access to required outputs and caches.

If a job fails on only one OS, preserve logs and compare the working directory, shell, Java version, environment variables, file permissions, and output paths. A small difference in one of these factors can expose a non-portable assumption in a build script.

## 15. Process for Troubleshooting an OS-Dependent Error

When encountering a build error appearing only on one operating system, follow this sequence:

1. **Identify the execution environment:** OS, shell, user, Java version, and build tool version.
2. **Identify the working directory:** check which directory the command was invoked from and where relative paths are resolved from.
3. **Inspect paths:** distinguish directory separators, path-list separators, and URLs; check casing, spaces, and special characters.
4. **Inspect how programs are invoked:** use the proper wrapper script or executable for the OS.
5. **Check permissions:** confirm scripts can run and the process has read/write access to needed directories.
6. **Check line endings and encoding:** especially for shell scripts, batch scripts, and config files.
7. **Inspect task graph and outputs:** confirm generators run at the right time, the compiler sees sources, and artifacts are written where expected.
8. **Reproduce in CI or matching environment:** verify the change fixes the error on the failing OS.

## 16. Principles to Remember

- Use `Path`/`Paths` in Java and Gradle/Maven path APIs instead of manually joining `\` or `/`.
- Distinguish directory separators (`File.separator`) from classpath/PATH item separators (`File.pathSeparator`).
- Relative paths depend on the process's working directory; do not assume they are computed from source file locations.
- Use `gradlew.bat` on Windows and `./gradlew` on Linux/macOS; Maven Wrapper also has separate scripts per platform.
- Preserve POSIX script executable bits in Git and normalize line endings with `.gitattributes` when a repository has cross-platform scripts.
- Do not assume filesystems are always case-sensitive or always case-insensitive.
- Grant proper permissions to the build user, output directories, and caches; avoid using Administrator/root privileges as a default fix.
- Use Java toolchains and environment configuration instead of hard-coding JDK installation paths.
- Test builds on corresponding runners if the project supports multiple operating systems.

Cross-platform build capability comes from decoupling project logic from machine-specific assumptions. When paths are handled with proper APIs, build tasks declare explicit inputs/outputs, wrappers are invoked properly, and permissions are configured accurately, the same Java project can build consistently across Windows, Linux, and macOS.
