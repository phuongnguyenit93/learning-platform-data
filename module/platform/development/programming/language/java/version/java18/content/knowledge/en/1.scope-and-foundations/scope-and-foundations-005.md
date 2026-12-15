# Verifying That java, javac, javadoc, and jwebserver Belong to the Same JDK Using Paths and Version Information

> **Chapter:** Scope and Foundations  
> **Module:** `JAVA_VERSION_JAVA18`  
> **Goal:** Accurately identify the four tools invoked from the terminal, cross-check installation paths and runtime versions, and resolve cases where `PATH`, `JAVA_HOME`, symlinks, shims, IDEs, or build tools cause a machine to mix multiple JDKs. The illustrated commands apply to modern JDKs supporting Java 18 tools and newer.

## 1. Why Check Both Paths and Versions?

A single machine can have JDK 17, 21, and 25 installed side by side. The terminal might invoke `java` from JDK 25, while `javac` or `javadoc` comes from JDK 17 due to `PATH` ordering. A `jwebserver` command could come from a third installation.

In that situation, output like:

~~~text
java 25.0.x
javac 17.0.x
javadoc 25.0.x
jwebserver 21.0.x
~~~

immediately reveals an inconsistent environment. Even when all four commands report major version 25, looking solely at the version number is not enough to prove they come from **the same installation**: they may belong to different vendors, patch builds, or JDK directories.

For the Java 18 module, checking this matters because the exercises rely on components introduced in JDK 18:

- **JEP 400:** UTF-8 default charset behavior in the default configuration.
- **JEP 408:** the `jwebserver` tool and the `jdk.httpserver` module.
- **JEP 413:** `{@snippet}` in `javadoc`'s standard doclet.
- **JEP 418:** `InetAddressResolverProvider` in the Java SE API.
- **JEP 416:** core reflection reimplemented with method handles; the `MethodHandle` API itself dates from Java 7.

A modern JDK such as Java 21 LTS or 25 LTS can run all these exercises. You must verify **the tools belong to the chosen JDK installation**, rather than checking only a single `java -version` command.

After this lesson, you will be able to:

1. Distinguish `JAVA_HOME` from command resolution via `PATH`.
2. List every executable named `java`, `javac`, `javadoc`, and `jwebserver` found by the shell.
3. Cross-check `bin` paths, versions, vendors, and `java.home` across tools.
4. Use absolute paths to run all four tools from a single chosen JDK.
5. Diagnose errors caused by `PATH`, symlinks/shims, runtime images lacking modules, or IDEs/build tools using a different JDK.

## 2. The Four Tools Have Distinct Roles and Version Displays

| Command | Role | How to check version | Signs to verify |
|---|---|---|---|
| `java` | Launches the JVM and Java applications | `java --version` | Runtime version, vendor, build |
| `javac` | Compiles Java source code into class files | `javac --version` | Compiler version |
| `javadoc` | Generates HTML documentation from source and doc comments | `javadoc --version` | Javadoc tool version |
| `jwebserver` | Runs Simple Web Server to serve static files | `jwebserver --version` | Simple Web Server tool version |

All four tools normally reside in the `bin` directory of the same JDK:

~~~text
jdk-25/
├── bin/
│   ├── java[.exe]
│   ├── javac[.exe]
│   ├── javadoc[.exe]
│   └── jwebserver[.exe]
├── conf/
├── include/
├── jmods/
└── lib/
~~~

On Windows, executable filenames normally carry the `.exe` suffix; on Linux/macOS they normally have no extension. Other components of the JDK layout may vary by platform and distributor.

`jwebserver` belongs to the `jdk.httpserver` JDK module. Therefore, a custom runtime image created with `jlink` might not contain this module; a missing command does not necessarily mean a full JDK installation is broken.

**Key rule:** Check three types of evidence:

- **Executable path:** which file did the shell locate?
- **Version/runtime details:** which version, vendor, and runtime home does that executable report?
- **Usability:** are the required tool and module actually present and runnable?

No single piece of evidence replaces the other two.

## 3. Understanding `PATH` and `JAVA_HOME` Properly

### 3.1. `PATH` Decides Which Bare Command Runs

When you enter:

~~~shell
java --version
~~~

the shell or operating system searches for the `java` executable using command resolution and the order of directories in `PATH`. With multiple JDKs installed, whichever directory appears earlier normally wins.

Example:

~~~text
PATH:
  C:\Program Files\Java\jdk-17\bin
  C:\Program Files\Eclipse Adoptium\jdk-25\bin
  C:\Windows\System32
~~~

Both `java` and `javac` may be picked up from JDK 17 because that directory precedes JDK 25.

### 3.2. `JAVA_HOME` Does Not Automatically Control Every Command

`JAVA_HOME` is an environment variable used by many IDEs, build tools, and scripts to locate a JDK. The Java launcher itself has no obligation to switch to `JAVA_HOME` when a user types `java`. Bare commands are still resolved via `PATH`.

A configuration can conflict:

~~~text
JAVA_HOME = C:\Program Files\Eclipse Adoptium\jdk-25
PATH      = C:\Program Files\Java\jdk-17\bin;...
~~~

When that happens:

- Scripts reading `JAVA_HOME` may invoke JDK 25.
- Typing `java` in the terminal may run JDK 17.
- The IDE may use a third JDK via Project SDK.

Therefore, always check **`JAVA_HOME`, `PATH`, and the actual path of each command**.

### 3.3. Symlinks, Shims, and Version Managers

Some systems do not point directly at the JDK:

- Linux may use `/usr/bin/java` pointing through `/etc/alternatives/java`.
- macOS may use a system launcher/shim or select a JDK via `/usr/libexec/java_home`.
- Windows may have an Oracle Java Path shim or linked directories.
- SDKMAN, jenv, asdf, mise, and other version managers can alter `PATH` per terminal or project.

When the first resolved path looks different from `JAVA_HOME/bin`, do not immediately conclude it is a different JDK. Inspect the symlink/shim target and verify the `java.home` runtime property. Conversely, do not assume two different paths belong to the same installation just because they print the same major version.

## 4. Checking on Windows PowerShell

### 4.1. List Every Command Found by PowerShell

Open PowerShell and run:

~~~powershell
Get-Command java, javac, javadoc, jwebserver -All |
    Select-Object Name, CommandType, Source, Path
~~~

This lists every resolution match in PowerShell, including applications and other command types such as aliases or functions. If multiple applications share a name, inspect their order and paths.

Next, use `where.exe` to list executables along `PATH`:

~~~powershell
where.exe java
where.exe javac
where.exe javadoc
where.exe jwebserver
~~~

**Note:** In PowerShell, `where` is usually an alias for `Where-Object`. Invoke `where.exe` explicitly to use the Windows utility.

You can inspect an individual path found:

~~~powershell
Get-Item 'C:\Program Files\Eclipse Adoptium\jdk-25\bin\java.exe' |
    Format-List FullName, LinkType, Target
~~~

If the file is a symlink or reparse point, inspect `LinkType` and `Target` where PowerShell provides them. A shim may forward to an executable elsewhere; verify the final target and runtime properties.

### 4.2. Inspect `JAVA_HOME` and `PATH` Entries

~~~powershell
$env:JAVA_HOME
$env:Path -split ';'
~~~

For example, `JAVA_HOME` should point to the JDK root directory:

~~~text
C:\Program Files\Eclipse Adoptium\jdk-25.0.x
~~~

Do not point it directly at the `bin` directory if tools expect the JDK home. The directory containing commands is `$env:JAVA_HOME\bin`.

### 4.3. Run All Four Tools Using Absolute Paths

This is the direct way to guarantee commands in a check come from **the same chosen JDK directory**:

~~~powershell
$jdkHome = $env:JAVA_HOME
if (-not $jdkHome) {
    throw 'JAVA_HOME is not set.'
}

$bin = Join-Path $jdkHome 'bin'
$tools = @(
    'java.exe',
    'javac.exe',
    'javadoc.exe',
    'jwebserver.exe'
)

foreach ($tool in $tools) {
    $path = Join-Path $bin $tool
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
        throw "Not found: $path"
    }
    Get-Item -LiteralPath $path |
        Select-Object FullName, Length
}
~~~

Then invoke version checks using those exact paths:

~~~powershell
& (Join-Path $bin 'java.exe') --version
& (Join-Path $bin 'javac.exe') --version
& (Join-Path $bin 'javadoc.exe') --version
& (Join-Path $bin 'jwebserver.exe') --version
~~~

Because all paths are joined from the same `$jdkHome\bin`, this check does not depend on `PATH` order. If a file is missing, the selected JDK or runtime image lacks that tool.

### 4.4. Compare Default Commands Against the Selected JDK

After running with absolute paths, check whether bare commands point to the exact same files:

~~~powershell
$names = 'java', 'javac', 'javadoc', 'jwebserver'
foreach ($name in $names) {
    $resolved = Get-Command $name -ErrorAction Stop
    $expected = Join-Path $bin ($name + '.exe')

    [pscustomobject]@{
        Tool        = $name
        CommandType = $resolved.CommandType
        Resolved    = $resolved.Path
        Expected    = $expected
        SamePath    = ($resolved.CommandType -eq 'Application' -and
                       $resolved.Path -ieq $expected)
    }
}
~~~

If `SamePath` is `False`:

- `PATH` may prioritize another JDK.
- PowerShell may be invoking an alias/function/wrapper.
- The resolved path may contain a symlink/shim, requiring target inspection before comparing path strings.

`True` for all four is a good sign: default commands point to the exact executables in the selected JDK. In environments with symlinks or shims, combine `java.home` and target checks to avoid false mismatches due to path representation.

## 5. Checking on Linux and macOS

### 5.1. See Where the Shell Resolves Commands

Run:

~~~shell
type -a java javac javadoc jwebserver
command -v java
command -v javac
command -v javadoc
command -v jwebserver
~~~

`type -a` shows aliases, functions, and multiple same-named executables depending on the shell. `command -v` returns the current resolution result. In Bash, if you just updated `PATH` and the shell still remembers the old location, run:

~~~shell
hash -r
~~~

In Zsh, you can run `rehash` to refresh the command hash.

On Linux with GNU coreutils, you can see the path after resolving symlinks:

~~~shell
readlink -f "$(command -v java)"
readlink -f "$(command -v javac)"
readlink -f "$(command -v javadoc)"
readlink -f "$(command -v jwebserver)"
~~~

`readlink -f` is not a standard option on every operating system; default macOS does not provide the exact GNU behavior. On macOS, list installed JDKs with:

~~~shell
/usr/libexec/java_home -V
~~~

Then select a specific JDK for the shell session:

~~~shell
export JAVA_HOME="$(/usr/libexec/java_home -v 25)"
export PATH="$JAVA_HOME/bin:$PATH"
rehash
~~~

On Linux, set `JAVA_HOME` to the JDK directory provided by your package manager or distributor. Do not copy an example path from another machine, because directory names depend on vendor and build.

### 5.2. Run Tools Using Paths Under `JAVA_HOME`

~~~shell
printf 'JAVA_HOME=%s\n' "$JAVA_HOME"

"$JAVA_HOME/bin/java" --version
"$JAVA_HOME/bin/javac" --version
"$JAVA_HOME/bin/javadoc" --version
"$JAVA_HOME/bin/jwebserver" --version
~~~

If all four commands succeed, you have confirmed the specified JDK contains all the executables. This is a stronger check than bare commands because the shell cannot select another installation via `PATH`.

You can print the actual resolved locations:

~~~shell
for tool in java javac javadoc jwebserver; do
    printf '%-12s %s\n' "$tool" "$(command -v "$tool")"
done
~~~

On Linux, compare `readlink -f` output for the four commands against `$JAVA_HOME/bin` after symlink resolution. On macOS, combine `type -a`, `/usr/libexec/java_home -V`, and the runtime properties in the next section.

## 6. Cross-Checking Version, Vendor, and Runtime Home

### 6.1. Versions of the Four Tools

Run the version commands from the chosen JDK:

~~~shell
java --version
javac --version
javadoc --version
jwebserver --version
~~~

The output normally shows the corresponding major version, e.g., `25` or `21`. Some tools print extra build/patch details, while others print a short version. Do not compare entire strings by eye and draw conclusions solely from formatting.

Cross-check:

- Major version must match the expected JDK.
- Patch version should align within the same build set.
- Vendor/build/runtime version should be consistent where tools report that information.
- Executable paths must belong to the same JDK home or verified targets.

If `java` is 25 and `javac` is 21, the environment is out of sync. If both are 25 but one comes from Temurin and the other from Oracle JDK, they are not from the same distribution despite sharing a major version.

### 6.2. Inspecting `java` Runtime Properties

Run:

~~~shell
java -XshowSettings:properties -version
~~~

In the output, look at:

| Property | Meaning |
|---|---|
| `java.home` | Runtime home actually used by the running JVM |
| `java.vendor` | Runtime vendor |
| `java.version` | Java version |
| `java.runtime.version` | Full runtime version, usually containing patch/build |
| `os.arch` | CPU architecture reported by the runtime |

`java.home` is especially helpful when the `java` command is a shim or symlink: it reveals the actual runtime home, not just the command string typed by the user.

In JDK 9 and later, the runtime layout changed compared to the separate JRE model in older releases. When working with modern JDKs, treat `java.home` as the active runtime image path and compare it against your chosen JDK installation; do not assume every version has a `jre` subdirectory.

### 6.3. Inspecting the JVM Running Inside `javac` and `javadoc`

These two tools support the `-J` option to pass flags directly to the JVM executing the tool. Thus you can check the runtime version:

~~~shell
javac -J-version
javadoc -J-version
~~~

Or inspect runtime properties:

~~~shell
javac -J-XshowSettings:properties -version
javadoc -J-XshowSettings:properties --version
~~~

The `java.home`, `java.vendor`, and `java.runtime.version` lines from the JVM running the compiler/doclet help detect cases where a wrapper or environment invokes the tool with a different runtime.

Tool documentation confirms `javac -J` and `javadoc -J` pass options to the tool's own runtime. Do not confuse this result with the library version your program will run against in production.

**Specifically for `jwebserver`:** the tool specification documents `--version` to print the tool version, but do not assume it supports every `-J` option identically to `javac` and `javadoc`. The clearest verification is to invoke the `jwebserver` executable via its absolute path in the same `JAVA_HOME/bin` and check its version.

### 6.4. Example Passing Results Table

| Tool | Path | Version | Conclusion |
|---|---|---|---|
| `java` | `.../jdk-25/bin/java` | `25.0.x` | Same JDK |
| `javac` | `.../jdk-25/bin/javac` | `25.0.x` | Same JDK |
| `javadoc` | `.../jdk-25/bin/javadoc` | `25.0.x` | Same JDK |
| `jwebserver` | `.../jdk-25/bin/jwebserver` | `25.0.x` | Same JDK |

This table is illustrative only. Replace paths and versions with actual outputs on your machine. A passing result requires **the same standardized JDK home/target**, matching versions, and tools that actually execute.

## 7. Checking Modules and Simple Web Server Usability

`jwebserver` is a tool belonging to the `jdk.httpserver` JDK module. After checking the executables, inspect the module with:

~~~shell
java --describe-module jdk.httpserver
~~~

Or list modules:

~~~shell
java --list-modules
~~~

On Windows you can filter the output:

~~~powershell
& (Join-Path $bin 'java.exe') --list-modules |
    Select-String '^jdk\.httpserver@'
~~~

On Linux/macOS:

~~~shell
"$JAVA_HOME/bin/java" --list-modules | grep '^jdk\.httpserver@'
~~~

If the module is absent in the running runtime, you may be using a custom runtime image built with a minimal module set. A full JDK normally includes the module and command, whereas a trimmed runtime image may lack `jwebserver`.

When practical verification is needed, run the server against a test directory containing non-sensitive content:

~~~shell
jwebserver -b 127.0.0.1 -p 8000 -d public
~~~

In another terminal:

~~~shell
curl -I http://127.0.0.1:8000/
~~~

Then stop with `Ctrl+C`. `jwebserver` serves static files over HTTP/1.1, supporting `GET` and `HEAD`; it is not a production server and does not provide HTTPS/HTTP/2. This test verifies the tool can start and serve resources in the current environment.

## 8. Ensuring IDE, Maven/Gradle, and CI Also Use the Expected JDK

Even when all four terminal commands are consistent, a project can still build with a different JDK.

### 8.1. IDEs Can Have Their Own Project SDK

IDEs typically have at least two independent settings:

- The JDK running the IDE itself.
- The JDK/SDK used to compile and run the project.

Select the right **Project SDK**, **language level**, and run/debug configurations. Then inspect build task output and run a small class printing `java.home`, `java.vendor`, and `java.runtime.version`. Do not infer the Project SDK solely from a terminal open outside the IDE.

### 8.2. Maven and Gradle Can Use a Separate JDK

With Maven, check:

~~~shell
mvn -version
~~~

The output normally shows the Java version and Java home that Maven runs on. Also check compiler/toolchain configuration if the project selects a different JDK for compilation.

With Gradle, check:

~~~shell
gradle --version
~~~

Or use the project wrapper:

~~~shell
./gradlew --version
~~~

On Windows:

~~~powershell
.\gradlew.bat --version
~~~

Gradle can run its daemon on a different JVM than the toolchain used to compile source code. Check **Gradle runtime JVM**, **Java toolchain**, daemon config, and IDE settings. Do not treat a single version command's output as proof that every build task uses the same JDK.

### 8.3. CI Must Log Versions and Paths

In your pipeline, add a diagnostic step before building:

~~~shell
java --version
javac --version
javadoc --version
jwebserver --version
java -XshowSettings:properties -version
~~~

If the pipeline uses containers or runners with multiple JDKs, also log `JAVA_HOME`, executable paths, and vendor. Pin the major version per project requirements, while updating patches according to the distributor's security policy.

**Example:** A developer laptop uses Temurin 25, CI uses Oracle JDK 25, and production uses Corretto 21. That can be a valid design if the project tests the right runtime and API target matrix. However, you must not describe all three as "the same JDK." They are different distributions/versions.

## 9. Common Failure Scenarios

| Symptom | Possible cause | Resolution |
|---|---|---|
| `java --version` is 25, `javac --version` is 17 | `PATH` places JDK 17 before JDK 25 | Check `where.exe`/`type -a`, fix `PATH` or invoke by absolute path |
| All four versions are 25, yet paths span multiple directories | Multiple installs/vendors of the same major | Pick one JDK home and invoke all four files from the same `bin` |
| `JAVA_HOME` is 25, yet bare commands run 17 | `JAVA_HOME` does not imply `PATH` | Put `JAVA_HOME/bin` ahead in `PATH` or use absolute paths |
| `java.home` differs from expected path | Shim, symlink, wrapper, or different runtime image | Check target and runtime properties, inspect command resolution |
| `jwebserver` not recognized | JDK lacks tool, wrong `PATH`, or trimmed runtime image | Check `jdk.httpserver` and executables in JDK home |
| `javadoc`/`javac` version is right, yet tool JVM differs | Wrapper or tool flags altered runtime | Use `-J-version`, `-J-XshowSettings:properties` |
| Terminal is right, yet IDE builds wrong | Project SDK differs from terminal | Fix Project SDK/toolchain and inspect build logs |
| Terminal is right, yet CI differs | Runner/container uses another image or `PATH` | Declare JDK in pipeline, log vendor/version/home |
| Two commands print same version, different vendor | Same major does not mean same distribution | Check `java.vendor` and install path |
| After changing `PATH`, old version still appears | Shell command cache or stale terminal | Open new terminal; Bash `hash -r`; Zsh `rehash` |

Do not fix issues by randomly deleting other JDKs. Multiple projects may require multiple major versions. Simply pick the right JDK for each project and ensure that project's commands resolve consistently.

## 10. Short Repeatable Verification Procedure

When receiving a new machine or CI runner, follow in order:

1. **Record requirements:** JDK major, vendor, OS/architecture, patch policy, and required tools.
2. **Check environment variables:** `JAVA_HOME`, `PATH`; identify any active version managers or shims.
3. **List resolved commands:** Windows uses `Get-Command -All`/`where.exe`; Linux/macOS uses `type -a`/`command -v`.
4. **Select a concrete JDK home:** confirm the install directory and executables inside `bin`.
5. **Run by absolute path:** invoke `java`, `javac`, `javadoc`, `jwebserver` from the same `JAVA_HOME/bin`.
6. **Compare versions:** major, patch/build, and vendor where available.
7. **Check runtimes:** `java.home` of `java`; `-J-version` and `-J-XshowSettings:properties` of `javac`/`javadoc`.
8. **Check modules:** `jdk.httpserver` is present in the runtime and `jwebserver` starts.
9. **Check project environments:** IDE, build tool, CI, runtime image.
10. **Save a record:** versions, vendor, paths, results, test date, and anything left unverified.

A passing check can accurately state:

> "In this terminal session, all four executables were invoked directly from the `bin` directory of the same JDK home. Versions match; the runtime home/vendor of the JVM and the two tool JVMs were cross-checked; module `jdk.httpserver` is present and `jwebserver` starts."

Do not make broader claims such as "all IDEs, CI, and production use the same JDK" without verifying those environments.

## 11. Practice Exercises

### Exercise 1 — Detect an Out-of-Sync `PATH`

Install or use two existing JDKs of different major versions. Place the older JDK before the newer JDK in `PATH`. Run the four version commands and list the resolved paths.

**Passing criteria:** Explain why installing a new JDK is not enough; identify the exact executables the shell is invoking.

### Exercise 2 — Force All Four Tools to Use One JDK Home

Set `JAVA_HOME` to the target JDK. Invoke all four executables via absolute paths `JAVA_HOME/bin` (or `JAVA_HOME\bin` on Windows). Compare versions and paths against bare commands.

**Passing criteria:** All four commands run from the same JDK home; detect if bare commands still point to another JDK.

### Exercise 3 — Cross-Check Tool Runtime Homes

Run `java -XshowSettings:properties -version`, `javac -J-XshowSettings:properties -version`, and `javadoc -J-XshowSettings:properties --version`. Record `java.home`, `java.vendor`, and `java.runtime.version`.

**Passing criteria:** Explain that `-J` passes options to the JVM running the tool; do not assume `jwebserver` supports `-J` if the tool specification does not document it.

### Exercise 4 — Verify Simple Web Server

Check `jwebserver --version` and module `jdk.httpserver`, then start the loopback server on a test directory and send a HEAD request.

**Passing criteria:** Distinguish an executable's presence from the module/runtime actually starting; recognize the server is only for static file testing.

### Exercise 5 — Check the Build Environment

Open a project in your IDE, run the Maven or Gradle wrapper, and compare the build tool's JDK with your terminal JDK. Record any intentional differences.

**Passing criteria:** Do not conflate Project SDK, Gradle/Maven runtime, and Java toolchain; know where to adjust when building with the wrong JDK.

## 12. Environment Verification Report Template

You can save the following template in a project report:

~~~text
Verification date:
OS / CPU architecture:
Expected JDK home:
JAVA_HOME:
PATH (relevant JDK directories):
java command path:
javac command path:
javadoc command path:
jwebserver command path:
java version / vendor / runtime version:
javac version:
javac JVM home / vendor:
javadoc version:
javadoc JVM home / vendor:
jwebserver version:
jdk.httpserver present:
IDE Project SDK:
Maven/Gradle JVM:
CI JDK:
Result:
Known discrepancies:
~~~

A report is valuable when it contains real outputs and the test date. Whenever a JDK receives a patch update or vendor change, re-run the workflow to confirm `PATH`, runtimes, and tools have not become mixed.

## 13. Official Reference Documentation

- [The Java Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): launcher options and how to inspect runtime details.
- [The Javac Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): `--version` and `-J` to pass options to the JVM running the compiler.
- [The Javadoc Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javadoc.html): `--version`, `-J`, and checking the JVM running Javadoc.
- [The Jwebserver Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jwebserver.html): `--version`, bind/port/directory options, and server limits.
- [Module jdk.httpserver — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/module-summary.html): module providing `jwebserver` and the Simple Web Server API.
- [Java SE & JDK 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/): look up modules and APIs of the exact JDK.
- [JEP 408 — Simple Web Server](https://openjdk.org/jeps/408): feature goals and scope.
- [JEP 413 — Code Snippets in Java API Documentation](https://openjdk.org/jeps/413): snippet feature in the standard doclet.
- [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): default charset change.
- [JEP 418 — Internet-Address Resolution SPI](https://openjdk.org/jeps/418): resolver SPI.
- [JEP 416 — Reimplement Core Reflection with Method Handles](https://openjdk.org/jeps/416): core reflection implementation change.

**Final required outcome:** Identify all four executables, know where each comes from, prove they belong to the same JDK home via paths and version/runtime properties, and confirm required modules/tools actually work. This provides a solid foundation for practicing Java 18 changes on a modern JDK without confusion across multiple installations.
