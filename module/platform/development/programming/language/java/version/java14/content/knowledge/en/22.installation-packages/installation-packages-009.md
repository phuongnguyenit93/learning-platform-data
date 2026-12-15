# Paths with Spaces, Permissions, and Launch Logs for Java Installers

## 1. Overview

When packaging a Java application with `jpackage` into an **application image** or **native installer**, three error categories are frequently confused:

- **Paths with spaces**: directories such as `C:\Build Workspace\My App\input files`, `C:\Program Files\Example Vendor`, and launcher names like `Space Log App.exe` must be passed accurately as **a single argument** through the command shell.
- **Permissions**: permissions to **build**, permissions to **install the package**, and permissions for the **application to write files at runtime** are separate concerns. An app installed cleanly into `Program Files` might still lack permission to write logs right next to its JAR.
- **Logs**: `jpackage --verbose` records diagnostics at **build time**, `msiexec /L*v` applies to **Windows MSI installation**, and **launch logs** must come from the console or a logger inside the application. These three log types cannot substitute for one another.

This lesson teaches techniques still supported in current JDKs. `jpackage` appeared in Java 14 in an incubating phase and became **production-ready in Java 16 (JEP 392)**; the hands-on examples use stable Java 17+ APIs and modern `jpackage`, **without using the old incubator module**.

## 2. Three Stages of a Java Package

```text
Source code + JAR + resources
         |
         v
BUILD: javac / jar / jpackage
  --input, --main-jar, --dest, --temp
  Log: --verbose and staging directory
         |
         v
INSTALL: MSI/EXE or PKG/DMG/DEB/RPM
  Install scope, filesystem permissions, policy
  Log: installer/OS-specific mechanism
         |
         v
RUN: native launcher -> Java runtime -> main()
  Classpath/modules, args, working directory
  Log: stdout/stderr or application file log
```

| Symptom | First layer to check | Information needed |
| --- | --- | --- |
| `jpackage` cannot find `app.jar` | Build | `--input` and `--main-jar` paths |
| `jpackage` fails to write output | Build | Write permissions on `--dest`/`--temp`, `--verbose` |
| MSI reports an error or rolls back | Install | MSI verbose log, install permissions, exit code |
| Double-clicking app shows no response | Run | Launcher, console, app startup log |
| App runs in IDE but fails from shortcut | Run | Working directory, resources, and runtime |
| Runs only as administrator | Run or install | ACLs, where the app writes data |
| Log cannot be found | Depends on stage | Was the right kind of log even produced? |

A **successfully built app image** does not prove the **installer will install cleanly**. Likewise, a successful install does not prove standard users have permission to write runtime files.

## 3. Paths Containing Spaces: Passing Arguments Properly

Paths like these are completely normal:

```text
C:\Build Workspace\My Java App\input files\app.jar
C:\Build Workspace\My Java App\output image\
C:\Program Files\Example Vendor\Space Log App\
C:\Users\Example User\AppData\Local\Example Vendor\Space Log App\logs\
```

**Wrong in PowerShell:**

```powershell
# INTENTIONALLY WRONG: spaces split --input into multiple tokens.
jpackage --input C:\Build Workspace\input files --name Demo

# INTENTIONALLY WRONG: executable path gets split.
C:\Program Files\Example Vendor\Space Log App.exe
```

**Right:** use variables holding paths and invoke executables with `&`:

```powershell
$inputDir = "C:\Build Workspace\My Java App\input files"
$destDir = "C:\Build Workspace\My Java App\output image"

jpackage --type app-image --name "Space Log App" --input $inputDir --dest $destDir --main-jar app.jar --main-class demo.SpaceLogMain

$launcher = "C:\Program Files\Example Vendor\Space Log App\Space Log App.exe"
& $launcher
& $launcher "North Region"
```

In the last command, `"North Region"` is **one argument to the application**, not two arguments `North` and `Region`.

### 3.1. Argument Arrays Are Safer for Long Commands

```powershell
$options = @(
    "--type", "app-image",
    "--name", "Space Log App",
    "--input", "C:\Build Workspace\My Java App\input files",
    "--dest", "C:\Build Workspace\My Java App\output image",
    "--main-jar", "app.jar",
    "--main-class", "demo.SpaceLogMain",
    "--win-console"
)

& jpackage @options
```

`@options` is **PowerShell array splatting**. Each element is one argument, reducing the risk of splitting on spaces by mistake. Never build a command string from user input and pass it to `Invoke-Expression`; that risks command injection and broken quoting.

In particular, `jpackage`'s `--arguments` option has its own parsing rules for **default arguments**. If a default value contains spaces, test the real launcher to verify the element count in `String[] args`. Passing a path with spaces to an option and declaring **multiple default arguments** are two separate quoting issues.

### 3.2. Java `Path` Does Not Need Shell-Style Quotes

```java
import java.nio.file.Path;

Path file = Path.of("C:\\Build Workspace\\My Java App\\data.txt");
```

This is a snippet inside a Java method. `Path.of` accepts a **path value**, not a shell command; never wrap a path in double quotes to "escape spaces." Two backslashes in a Java string literal produce **one** literal backslash.

When Java needs to invoke another process, use an argument list:

```java
Process process = new ProcessBuilder(
        executable.toString(),
        "--file", inputFile.toString(),
        "--region", "North Region"
).start();
```

This snippet assumes `executable` and `inputFile` are existing `Path` variables. `ProcessBuilder` passes each argument individually and does not ask you to concatenate a shell command string.

### 3.3. Linux/macOS Follow Different Quoting Rules

```bash
input_dir="$HOME/Build Workspace/input files"
dest_dir="$HOME/Build Workspace/output image"

jpackage --type app-image --name "Space Log App" --input "$input_dir" --dest "$dest_dir" --main-jar app.jar --main-class demo.SpaceLogMain
```

In POSIX shells, remember to **quote variables** like `"$input_dir"` when spaces exist. `jpackage` does not package native installers across operating systems: run the tool on the **target OS** to build its corresponding package format.

## 4. Key Path Options of `jpackage`

| Option | Points to | Rule |
| --- | --- | --- |
| `--input` | Directory holding input JARs/resources | Must exist and be readable |
| `--main-jar` | Main JAR **relative to `--input`** | `app.jar` must reside inside input |
| `--dest` | Directory holding generated image/installer | Must be writable |
| `--temp` | **New or empty** temporary directory | Must be writable; retained when specified |
| `--runtime-image` | Pre-built runtime if used | Matches OS/architecture, includes needed modules |
| `--install-dir` | **Native package** install location | Not a runtime log location |
| `--icon` | Input icon file | Valid path and format |

With `--temp`, the tool expects a new/empty directory and **retains staging files post-build** for diagnostics. If `--temp` is omitted, the tool typically creates and cleans up a temp folder automatically. Staging files may contain internal paths and configuration; do not store them permanently or in public locations.

### 4.1. Install Paths Differ by OS

- **Windows:** `--install-dir` is a **relative subpath** within the installation region. `--win-dir-chooser` can add a directory chooser dialog when running the Windows installer.
- **Linux/macOS:** an **absolute** path matching the system and package conventions may be used.
- **`--type app-image`:** creates a runnable application folder, **performing no installation**. Installer permissions and options can only be fully tested when building a native package.

Windows MSI example (**illustrative only, not executed in the test run**):

```powershell
$installerOptions = @(
    "--type", "msi",
    "--name", "Space Log App",
    "--input", "C:\Build Workspace\My App\input files",
    "--dest", "C:\Build Workspace\My App\packages",
    "--main-jar", "app.jar",
    "--main-class", "demo.SpaceLogMain",
    "--install-dir", "Space Log App",
    "--win-dir-chooser"
)

jpackage @installerOptions
```

Requires the **native packaging tools** expected by the JDK (Windows usually needs WiX). Do not confuse `--type msi` with `--type app-image`; install-time permissions only arise when actually running an installer.

## 5. Permissions: Build, Install, and Run Must Be Tested Separately

### 5.1. BUILD Permissions

Building needs **read** permission on JARs/resources and **write** permission on `--dest`/`--temp`. Failures can stem from ACLs, policies, full disks, or file locks. Build in a user workspace with proper permissions, capture `--verbose` logs, and inspect actual paths before elevating the entire pipeline.

### 5.2. INSTALL Permissions

`C:\Program Files` is typically a protected system location. Per-machine installers may require elevated rights depending on policy. On Windows, `jpackage` offers **`--win-per-user-install`** to request installation for the current user account where appropriate.

**Never assume per-user always avoids admin rights:** UAC, group policies, service registration, file associations, and special operations may still demand privileges.

| Scenario | What to do |
| --- | --- |
| Per-machine install | Check destination permissions, policies, UAC, and installer logs |
| Windows per-user install | Consider `--win-per-user-install`; test under a standard user |
| Custom install location | Use `--win-dir-chooser` if needed; test paths containing spaces |
| Service registration | Evaluate the service account and its permissions |
| Linux DEB/RPM or macOS PKG | Follow package manager permissions and OS policies |

Never loosen `Program Files` permissions to world-writable to work around a logging or shortcut bug.

### 5.3. RUN Permissions

**Do not place mutable files right next to JARs/runtime** inside the install directory when running under a standard account. Avoid:

```java
// INTENTIONALLY ILLUSTRATES FRAGILE DESIGN:
Files.writeString(Path.of("startup.log"), "started");
```

`"startup.log"` is a **path relative to the working directory** (`user.dir`); it is not guaranteed to be in the image or a user-data directory. When launched via a shortcut, service, or different terminal, the working directory can change.

Separate:

- **Read-only assets:** JARs, templates, runtime, default configs bundled inside the image.
- **Writable state:** logs, caches, user-modified data/configs; must live in a writable directory.

| OS | Typical location for logs / user data |
| --- | --- |
| Windows | `%LOCALAPPDATA%\Vendor\Product\logs` |
| macOS | `~/Library/Logs/Product` or Application Support |
| Linux | `$XDG_STATE_HOME/product` or `~/.local/state/product` when XDG env var is unset |
| Service | Directory granted to the service account by admin, not assumed to be a desktop user profile |

These are **conventions**, not guarantees that every path is always writable. The application must create directories and handle `IOException`/`AccessDeniedException` properly.

**"Works when run as admin" is not a fix:** the code may be writing into a protected install folder. Fix the write location rather than demanding elevated privileges on every launch.

## 6. Distinguishing Three Log Layers

### 6.1. Build Log: `jpackage --verbose`

`--verbose` shows the packaging tool's steps. PowerShell example using `$options` declared earlier:

```powershell
$buildLog = "C:\Build Workspace\My App\jpackage-build.log"

& jpackage @options --verbose 2>&1 |
    Out-File -FilePath $buildLog -Encoding utf8

if ($LASTEXITCODE -ne 0) {
    throw "jpackage build failed; inspect build log"
}
```

Check the **exit code**, not merely whether the log file exists. In PowerShell 5.1, some native output lines may arrive on stderr; that alone does not prove the build failed.

**`--verbose` does not log Java `main` errors when users open the app post-install.** Use `--temp` to keep staging artifacts for build investigation, then clean them up safely when no longer needed.

### 6.2. Install Log: Windows Installer MSI

For an **actual MSI**, Microsoft supports verbose installation logging:

```cmd
mkdir "C:\Install Logs"
msiexec.exe /i "C:\Install Packages\Space Log App.msi" /L*v "C:\Install Logs\Space Log App-install.log"
```

- `/i` initiates installing the MSI package.
- `/L*v` records info and verbose logging.
- **The log's parent directory must already exist**; MSI will not create missing parent folders for logs.
- Both the MSI path and log path containing spaces must be quoted.

**Do not run install commands in unauthorized environments.** This example illustrates diagnostics, not an executed step in this lesson. `msiexec /L*v` **does not apply generally to every EXE installer** or an app-image folder; EXE wrappers may have their own flags.

### 6.3. Runtime Log: Console or Java Logger

A Windows CLI launcher can be built with `--win-console`, letting you see `System.out`, `System.err`, and stack traces when invoked from a terminal. It **does not create a log file by itself**.

```powershell
$launcher = "C:\Program Files\Example Vendor\Space Log App\Space Log App.exe"
$runLog = Join-Path $env:TEMP "space-log-app-run.log"

& $launcher "North Region" *> $runLog
$exitCode = $LASTEXITCODE

Get-Content -LiteralPath $runLog
Write-Output "exitCode=$exitCode"
```

Redirection works when the launcher has **console stdout/stderr**. For a GUI launcher opened by double-clicking, never depend on a terminal for logs: **initialize a file logger early in `main`** writing to a writable folder.

If an error happens **before Java `main` starts** (missing runtime, JAR, main class, or broken launcher), the Java logger **never gets a chance to create a file**. In that case, inspect the launcher, console, OS diagnostics, and image layout.

| Log | Layer | Used for |
| --- | --- | --- |
| `jpackage --verbose` | Build | Inputs, staging, `jlink`, package creation |
| `msiexec /L*v` | MSI install | Permissions, rollbacks, installer actions |
| stdout / stderr | Launcher / Java at runtime | Exceptions, immediate console output |
| App's `startup.log` | Java `main` after startup | Config and initialization state |

All logs can contain paths, arguments, or sensitive data. Enforce read permissions, size caps, rotation, and retention.

## 7. Standalone Java 17+ Program Writing a Startup Log

To test write permissions **without writing into the app image**, the program picks:

1. `APP_DEMO_LOG_ROOT` if set by the tester.
2. Otherwise, `LOCALAPPDATA` on Windows.
3. Otherwise, `user.home` as the demo fallback.

It then creates `Example Vendor/Space Log App/logs/startup.log`. This illustrates writing to a data area outside the image; in production, choose OS-standard paths and use a logging framework with rotation and locking.

Save as **`src/demo/SpaceLogMain.java`**:

```java
package demo;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Arrays;

public class SpaceLogMain {
    public static void main(String[] args) throws Exception {
        String configured = System.getenv("APP_DEMO_LOG_ROOT");
        String local = System.getenv("LOCALAPPDATA");

        Path base = configured != null && !configured.isBlank()
                ? Path.of(configured)
                : Path.of(local != null && !local.isBlank()
                        ? local : System.getProperty("user.home"));

        Path logDir = base.resolve("Example Vendor")
                .resolve("Space Log App").resolve("logs");
        Files.createDirectories(logDir);

        Path log = logDir.resolve("startup.log");
        Files.writeString(log,
                "start; args=" + String.join("|", args)
                        + System.lineSeparator(),
                StandardCharsets.UTF_8,
                StandardOpenOption.CREATE, StandardOpenOption.APPEND);

        System.out.println("argv=" + Arrays.toString(args));
        System.out.println("logPresent=" + Files.isRegularFile(log));
        System.out.println("cwdHasSpaces="
                + System.getProperty("user.dir").contains(" "));
        System.err.println("diagnostic=stderr-available");
    }
}
```

**Explanation:**

- `Path.resolve(...)` builds paths from components without adding shell quotes.
- `Files.createDirectories(...)` creates parent directories, or fails if permissions are missing.
- `Files.writeString(..., CREATE, APPEND)` creates the log or appends a line.
- `cwdHasSpaces` is purely a test check, **not permission validation**.
- `System.err` helps compare runtime observation via the console.

**Security:** the demo intentionally logs arguments to prove quoting works. In production, **never log tokens, passwords, or arguments holding sensitive data**. If writing logs fails, handle `IOException`/`AccessDeniedException` explicitly instead of swallowing errors silently.

## 8. Building and Testing with Multiple Paths Containing Spaces

Project layout:

```text
jpackage example <id>/
  source code/demo/SpaceLogMain.java
  compiled classes/
  input files/app.jar
  output image/
  build scratch/
  user data with spaces/
  other cwd/
```

### 8.1. Create the Workspace and Compile

In PowerShell, create an isolated workspace with a GUID to avoid reusing stale staging:

```powershell
$root = Join-Path $env:TEMP (
    "jpackage example " + [guid]::NewGuid().ToString("N")
)

$sourceDir = Join-Path $root "source code\demo"
$classes = Join-Path $root "compiled classes"
$input = Join-Path $root "input files"
$dest = Join-Path $root "output image"
$scratch = Join-Path $root "build scratch"
$userData = Join-Path $root "user data with spaces"
$otherCwd = Join-Path $root "other cwd"

foreach ($d in @($sourceDir,$classes,$input,$dest,
                 $scratch,$userData,$otherCwd)) {
    New-Item -ItemType Directory -Path $d -Force | Out-Null
}

# Save the Section 7 Java source into this file before running javac.
$sourceFile = Join-Path $sourceDir "SpaceLogMain.java"

javac --release 17 -d $classes $sourceFile
if ($LASTEXITCODE -ne 0) { throw "javac failed" }

jar --create --file (Join-Path $input "app.jar") -C $classes .
if ($LASTEXITCODE -ne 0) { throw "jar failed" }
```

`--main-jar app.jar` in the next step is a path **relative to `--input`**, avoiding baking in a developer's absolute path.

### 8.2. Create the App Image

```powershell
$jpArgs = @(
    "--type", "app-image",
    "--name", "Space Log App",
    "--input", $input,
    "--dest", $dest,
    "--temp", $scratch,
    "--main-jar", "app.jar",
    "--main-class", "demo.SpaceLogMain",
    "--arguments", "boot",
    "--win-console",
    "--verbose"
)

$buildLog = Join-Path $root "jpackage verbose build.log"

& jpackage @jpArgs 2>&1 |
    Out-File -FilePath $buildLog -Encoding utf8

if ($LASTEXITCODE -ne 0) {
    throw "jpackage failed; inspect build log"
}

$launcher = Join-Path $dest "Space Log App\Space Log App.exe"
Test-Path -LiteralPath $launcher
```

**Tested on Windows/JDK 24.0.2:** the app-image created native `Space Log App.exe` inside paths with multiple spaces. The build log existed, `--temp` was retained, and `javac --release 17` and `jar` succeeded. Building an app image **does not install an MSI/EXE installer**, so this test run does not replace testing installation permissions.

### 8.3. Run from a Different Working Directory

```powershell
$env:APP_DEMO_LOG_ROOT = $userData

Push-Location $otherCwd
try {
    & $launcher
    Write-Output "exit=$LASTEXITCODE"

    & $launcher "North Region"
    Write-Output "exit=$LASTEXITCODE"
}
finally {
    Pop-Location
}

$startupLog = Join-Path $userData (
    "Example Vendor\Space Log App\logs\startup.log"
)
Get-Content -LiteralPath $startupLog
```

**Output when run without arguments:**

```text
argv=[boot]
logPresent=true
cwdHasSpaces=true
diagnostic=stderr-available
exit=0
```

**Output when passing one argument containing spaces:**

```text
argv=[North Region]
logPresent=true
cwdHasSpaces=true
diagnostic=stderr-available
exit=0
```

**Contents of `startup.log`:**

```text
start; args=boot
start; args=North Region
```

Stdout and stderr line ordering can interleave due to buffering, yet every line and **exit code 0** were verified. `--arguments boot` supplies **default arguments only when no user arguments are given**. Calling `& $launcher "North Region"` replaces the default, so Java receives a single element `args[0] = "North Region"`.

### 8.4. Why Is This Test Valuable?

- `--input`, `--dest`, `--temp`, app name, and `.exe` filename all contained spaces and still built/ran cleanly.
- The code did not rely on an IDE working directory.
- The log file was written inside `APP_DEMO_LOG_ROOT` without needing write permission in the app-image.
- Both runs confirmed default arguments and user-supplied arguments.
- Build logs and runtime logs stayed cleanly separated for independent inspection.

In real deployments, also test the **native installer** and **non-administrator accounts** on the target OS.

## 9. Resource Loading and Working Directory

A very common mistake is using a relative path for a packaged resource:

```java
Path config = Path.of("config/default.properties");
```

This path relies on `user.dir`, which may not point to the JAR/image when launched via a shortcut or service. For resources inside the JAR, use the classpath resource API:

```java
try (var in = SpaceLogMain.class
        .getResourceAsStream("/config/default.properties")) {
    if (in == null) {
        throw new IllegalStateException("Missing packaged resource");
    }
    // Read the input stream.
}
```

This snippet assumes the corresponding resource actually resides in the JAR and, in modular apps, respects module encapsulation. For user-editable configs, store them in a user-data directory rather than trying to write back into the JAR.

## 10. Ordered Troubleshooting Workflow

1. **Identify the stage:** did `jpackage` fail at build, did the installer fail to install, or did the launcher fail to run?
2. **Verify paths and arguments:** pass each path as one argument; test the executable from terminal with `& $launcher` and spaced arguments.
3. **Check exit codes:** inspect `$LASTEXITCODE` from `javac`, `jar`, `jpackage`, the launcher, or the installer.
4. **Collect the right log:** build `--verbose`; MSI `/L*v`; runtime console/app logger. One log cannot replace another.
5. **Check permissions:** input readable, staging/dest writable, installer scope right, runtime permitted to write user-data dir.
6. **Check resources/dependencies:** are JARs/modules/libraries packaged, and does code rely on cwd/IDE?
7. **Use positive tests:** run from spaced paths as a standard user, write logs to an authorized location, and check exit codes.
8. **Fix at the right layer:** fix paths, minimal ACLs, or logger locations; never mask bugs by running elevated unconditionally.

| Error | Likely cause | Remediation |
| --- | --- | --- |
| `NoSuchFileException` | Wrong path, missing resource, different cwd | Check absolute path / resource API |
| `AccessDeniedException` | ACL/policy blocks write | Pick a writable directory, handle error |
| `jpackage` rejects option | Mis-split args, wrong-OS option | Use argument arrays, check `jpackage --help` |
| Launcher missing | Build/image failure or unexpected path | Check `--dest`, verbose log |
| GUI lacks console log | No console attached | Configure a file logger early |
| MSI rollback | Install permissions or installer action failure | Read `/L*v`; do not confuse with build log |
| Works only as admin | Protected directory read/written improperly | Fix file location and permission scope |

### 10.1. Things You Must Never Assume

- A path with spaces **does not equal** a permission failure; bad quoting and bad ACLs are separate bug classes.
- A successful install **does not mean** every user can write into the install folder.
- `jpackage-build.log` existing **does not mean** the build exited with code 0.
- Missing `startup.log` **does not prove** `main` never ran: the logger itself might have hit a permission error.
- `--win-console` **does not create** a runtime log file automatically.
- `msiexec /L*v` **does not apply** to app-images or arbitrary EXE wrappers.
- Copying just the native executable out of an app image **is not enough**, as it depends on the accompanying runtime and payload.
- Testing on Windows **does not prove** Linux/macOS bundles run: build and test on each respective host.

## 11. Exercises and Answers

**Question 1.** How do you pass `C:\Build Workspace\input files` to `--input`?

**Answer:** Quote the whole path or use a PowerShell variable `$inputDir` / argument array; never let the shell split it into multiple arguments.

**Question 2.** Why should you not write `startup.log` inside `C:\Program Files\Vendor\App`?

**Answer:** Standard users may lack write permissions; use an appropriate user-data/state/log directory and handle `IOException`.

**Question 3.** How do `--verbose` and `--win-console` differ?

**Answer:** `--verbose` enables **`jpackage` build** diagnostics; `--win-console` builds a Windows **console launcher** to observe app output at runtime.

**Question 4.** Why does a failing MSI need `/L*v` instead of just reading `jpackage --verbose`?

**Answer:** Build and install are two separate stages; the MSI log records Windows Installer actions and permission checks.

**Question 5.** Can `msiexec /L*v` be used on an app-image folder?

**Answer:** No; it applies to **MSI installation**, which an app-image does not perform.

**Question 6.** Running `& $launcher "North Region"`, how many arguments does Java `main` receive?

**Answer:** One argument `"North Region"`, matching `argv=[North Region]` in the demo.

**Question 7.** Does `Path.of("config.txt")` always point to the folder containing the EXE?

**Answer:** No. Relative paths resolve against the current working directory, which varies by how the app is launched.

**Question 8.** Does `--win-per-user-install` guarantee admin rights are never required?

**Answer:** No. It still depends on install scope, policies, and specific system actions.

**Question 9.** Why clean up `--temp` after debugging?

**Answer:** The working directory persists post-build; it can consume disk space and contain path/config details that should not be exposed.

**Question 10.** If the app works when elevated but fails for standard users, how do you fix it?

**Answer:** Identify the denied action in logs/stack traces and move writable data to an authorized directory; avoid requiring administrator elevation on every launch.

## 12. Pre-Release Checklist

- [ ] Using production-ready `jpackage`, without old incubator syntax.
- [ ] Tested `--type app-image` before shipping a native installer.
- [ ] All `--input`, `--dest`, `--temp`, JAR, and launcher paths passed intact despite spaces.
- [ ] No `Invoke-Expression` with commands built from user input.
- [ ] `--main-jar` is relative to `--input` and exists.
- [ ] Tested app filename, install folder, current working directory, and CLI arguments containing spaces.
- [ ] Read-only resources separated from writable logs/configs/caches.
- [ ] Log/runtime data files reside in user-data directories or service-account-writable locations.
- [ ] Tested under non-elevated accounts; never widened `Program Files` ACLs indiscriminately.
- [ ] Enabled `--verbose` for build diagnostics; checked exit codes and `--temp` staging.
- [ ] For MSI, used proper Windows Installer logging syntax and pre-created parent log folders.
- [ ] For Windows console launchers, used `--win-console`; GUI apps use their own file logger.
- [ ] No secrets logged; rotation, retention, and log access controls configured.
- [ ] Tested on every target OS/architecture without assuming cross-platform packaging.

## 13. Current Official Documentation

1. [Oracle Java SE 25 — jpackage command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jpackage.html): options `--input`, `--dest`, `--temp`, `--verbose`, `--install-dir`, `--win-console`, `--win-per-user-install`.
2. [Oracle Java SE 26 — Packaging Tool User's Guide](https://docs.oracle.com/en/java/javase/26/jpackage/index.html): app images, native installers, and runtimes.
3. [Oracle Java SE 25 — Manage the Installation](https://docs.oracle.com/en/java/javase/25/jpackage/manage-installation.html): install locations and console launchers.
4. [Microsoft Learn — Windows Installer Command-Line Options](https://learn.microsoft.com/en-us/windows/win32/msi/command-line-options): `/L*v` and requirement that the MSI log's parent directory exists.
5. [Microsoft Learn — Logging (Windows Installer)](https://learn.microsoft.com/en-us/windows/win32/msi/logging): logging and warnings about sensitive data.
6. [Oracle Java SE 17 — jpackage command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jpackage.html): usage with JDK 17.
7. [OpenJDK — JEP 392](https://openjdk.org/jeps/392): `jpackage` official since JDK 16.