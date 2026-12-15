# Java 10 – Compilation and Verification: Determining the Version of java, javac, and javap Tools

> **Topic:** Java 10 → **Compilation and Verification** → **Determining the Version of `java`, `javac`, and `javap` Tools**. This lesson presents how to accurately check the **version, path, and role** of the three Java tools; how to distinguish **JDK compiler, JVM runtime, disassembler, bytecode target**; and how to verify them in PowerShell, CMD, Linux, macOS, IDEs, Maven, Gradle, and Docker/CI. The core syntax still applies to **Java 17+ and modern JDK releases**. The examples were tested on **Azul Zulu OpenJDK 24.0.2**; Java 10 is the milestone of this learning topic, **not a recommendation to deploy an end-of-life JDK 10**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. State accurately that `java`, `javac`, and `javap` perform different tasks.
2. Correctly use `java -version` or `java --version` to check the **runtime launcher** version.
3. Use `javac -version` or `javac --version` to check the **compiler** version.
4. Correctly use **`javap -version`** to check the **class-file disassembler** version.
5. Know why you cannot assume `javap --version` is valid: the tested JDK 24 release rejected this option.
6. Distinguish `java -version` output on **stderr** from `java --version` output on **stdout**.
7. Locate the actual executable using `Get-Command`/`where.exe` on Windows and `command -v`/`type -a` on Unix.
8. Compare `JAVA_HOME`, `PATH`, aliases, symlinks, and JDK toolchains to find cases where the three tools do not belong to the same JDK.
9. Read `java.home`, `java.version`, `java.vendor`, and `Runtime.version().feature()`.
10. Compile and run a Java 17+ example, and use `javap -verbose` to inspect `major version: 61`.
11. Explain why a Java 10 class file has **major version 54**, even though the compiler installed on the machine may be a newer version.
12. Understand that `javac --release` checks source/API/bytecode target differently from `--source` and `--target`, but does not emulate the entire runtime.
13. Diagnose `UnsupportedClassVersionError` and cases where a tool does not exist.
14. Know that Maven/Gradle/IDEs and container images may select a different JDK than the terminal.
15. Standardize a verification checklist covering **tool versions + paths + artifact target + actual runtime** for a project.

**Conclusion:** `java -version`, `javac -version`, and `javap -version` tell you **which tool is being invoked**, whereas `javap -verbose` tells you **which format a class file was compiled into**. These two kinds of information are not the same and must not be used interchangeably.

## 2. Distinguishing the Three Tools and Their Outputs

| Tool | Role | Common Input | Output | Documented Version Syntax |
| --- | --- | --- | --- | --- |
| **`java`** | Java launcher that starts the JVM, a class, a JAR, or a module | Main class, `-jar`, Java options | Runs the application / VM information | `java -version`, `java --version` |
| **`javac`** | Java compiler | `.java` source, class/module paths, compiler flags | `.class` files and compiler diagnostics | `javac -version`, `javac --version` |
| **`javap`** | Class-file disassembler/inspector | Class name, `.class`, classpath | Fields, methods, bytecode, class metadata | **`javap -version`** |

Diagram:

~~~text
Selected Toolchain/JDK
   |
   +-- java  -> runs the Java program on the selected runtime
   |
   +-- javac -> compiles Source.java
   |                 |
   |                 v
   |              Source.class
   |              (major/minor version)
   |
   +-- javap -> reads/disassembles Source.class
~~~

**Common point of confusion:** `javap -version` does not "analyze the `.class` file." It only prints the release of `javap` itself. To find the Java target of a class file, use `javap -verbose` or read the class-file header directly according to the Java Virtual Machine Specification.

## 3. Five Basic Version-Check Commands

~~~bash
java -version
java --version
javac -version
javac --version
javap -version
~~~

Both `java` and `javac` can use `-version` or `--version` on modern JDKs according to the Oracle manuals. However, the `javap` manual specifies **`-version`**, not `--version` by default. On **JDK 24.0.2** as tested, the command:

~~~text
javap --version
Error: unknown option: --version
~~~

failed. Therefore, the following shell snippet is **not valid** for all tools:

~~~bash
# Do not apply the same --version flag to javap:
for tool in java javac javap; do
    "$tool" --version
done
~~~

Correct check commands:

~~~bash
java --version
javac --version
javap -version
~~~

When writing CI scripts, always check the **exit code**. A tool that prints "unknown option" still produces output text, but that is not a successful result.

### 3.1. Actual Output from the Tested JDK

On Windows with Zulu OpenJDK 24.0.2:

~~~text
> java -version
openjdk version "24.0.2" 2025-07-15
OpenJDK Runtime Environment Zulu24.32+13-CA (build 24.0.2+12)
OpenJDK 64-Bit Server VM Zulu24.32+13-CA (build 24.0.2+12, mixed mode, sharing)

> javac -version
javac 24.0.2

> javap -version
24.0.2
~~~

The `>` markers at the start of the transcript are command prompt indicators, **not extra characters to type**. Those lines are the **results on the test machine**, not the latest version or the expected value on every machine. Read the output on your own system instead of copying the string "24.0.2".

### 3.2. Why Does `javap` Print Only the Version Number?

In the tested build, `javap -version` prints only `24.0.2`, without a `javap` prefix. This is valid output: the documentation only guarantees that this option prints release information. A parser that requires `^javap ` may report an error even though the command succeeded.

## 4. `java -version` vs. `java --version`: Different stdout/stderr Streams

According to the current Java launcher manual:

- `java -version`: prints the product version to **stderr**, then exits.
- `java --version`: prints the product version to **stdout**, then exits.
- `java -showversion` / `--show-version`: prints the version and then continues processing the launch command if an application is specified.

POSIX shell example:

~~~bash
java --version > java-version.txt
~~~

normally writes the version text to the file via stdout. However:

~~~bash
java -version > java-version.txt
~~~

may produce an empty file because the version is printed to stderr. If you must capture `-version` in the same file:

~~~bash
java -version > java-version.txt 2>&1
~~~

**Do not conclude that an empty log file means Java is not installed.** First inspect the command exit code, stderr, and redirection behavior.

### 4.1. Version Output May Include Extra Warning Lines

For example, environment variables such as `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS`, or launcher wrappers can affect Java startup or print additional information. Do not parse the version by assuming it is **always on the exact first line** or that the output consists of only a single line; instead, check the exact command, exit code, and format for the supported JDK vendor/build.

### 4.2. "Java Installed" Does Not Mean All Three Tools Are Installed

A **runtime-only** or custom `jlink` image may include `java` without providing `javac` or `javap`. This is a valid design when an environment only runs applications. If a build requires a compiler, use an appropriate JDK/toolchain; do not install a compiler into a production image just to run a version command.

## 5. How to Read Version Numbers and Vendor Information

Example:

~~~text
openjdk version "24.0.2" 2025-07-15
OpenJDK Runtime Environment Zulu24.32+13-CA (build 24.0.2+12)
~~~

- `24` is the **feature version** of the tested runtime.
- `0.2` is the release/update portion of the version string; do not read it as a separate Java language feature.
- `2025-07-15` is the release date printed by the tested runtime.
- `Zulu...` is distribution/vendor build metadata.
- `64-Bit Server VM` describes the VM implementation/architecture.
- A different distribution may print a different `java`/`openjdk` name, vendor, or build string.

Java 9+ uses the modern version scheme defined by JEP 223; JEP 322 introduced time-based release versioning starting in Java 10. When verifying a real environment, you usually need the **feature release + exact update/build/vendor**, not just "this is Java 17".

### 5.1. Runtime Feature Differs from Compiler Target

A Java 24 JVM can run a class file targeting Java 17 (major 61). Similarly, a `javac` version 24 can compile with `--release 10` if that compiler supports release 10. **The compiler is still 24**; `--release` does not change the tool version.

## 6. The `javac` Tool: Knowing the Compiler Version Is Not Enough

~~~bash
javac -version
javac --version
javac --help
~~~

`--help` lists the `--release`, `--source`, and `--target` values supported by the **actual running JDK**. Do not hardcode an assumption that every future JDK will continue supporting compilation targeting Java 10.

### 6.1. `--release`, `--source`, and `--target` Differ

| Option | Controls | Limitations to Remember |
| --- | --- | --- |
| `--source N` | Java source/language syntax rules for release N | Does not automatically restrict all APIs to N |
| `--target N` | Class file format targeting N | Format alone does not guarantee API compatibility |
| **`--release N`** | Source/target together with the API surface of release N supported by the compiler | Does not emulate all runtime behavior; testing is still required |

When targeting Java 17 at runtime, prefer:

~~~bash
javac --release 17 -encoding UTF-8 -d out ToolchainEvidence.java
~~~

instead of only:

~~~bash
javac --source 17 --target 17 -d out ToolchainEvidence.java
~~~

With source/target alone, you can still accidentally reference APIs that exist only in a newer JDK if you do not configure the proper system/boot platform. `--release` helps verify compile-time API compatibility with N; however, it **does not replace integration tests running on JVM N**. Do not combine `--release` with `--source`/`--target` in the same command as if they stack.

### 6.2. `--release` Is Not "The Running JDK Version"

Example:

~~~text
javac executable version: 24.0.2
javac option:            --release 17
generated class major:   61
runtime used to test:    24.0.2
~~~

All four facts above can be true at the same time. Compiling for target 17 and running on 24 **does not prove** the application runs correctly on 17; if the project must support Java 17, verify it on an actual Java 17 runtime. Dependencies must also support that target runtime.

## 7. The `javap` Tool: Two Separate Kinds of Checks

**Checking the tool version:**

~~~bash
javap -version
~~~

**Inspecting class-file metadata:**

~~~bash
javap -verbose -classpath out ToolchainEvidence
~~~

Depending on the class output, it contains lines such as:

~~~text
minor version: 0
major version: 61
~~~

Meaning: the file targets **Java 17**, not "javap version 61". In the test, `javap -version` printed `24.0.2` and `javap -verbose` showed `major version: 61` — completely normal.

### 7.1. Useful Inspector Options Today

- `-verbose` or `-v`: view detailed class-file info, constant pool, and major/minor versions.
- `-c`: print disassembled Java bytecode instructions.
- `-p` or `-private`: print private members.
- `-sysinfo`: path, size, date, and SHA-256 hash information when supported.
- `--class-path`/`-classpath`: specify where to look for classes to avoid reading stale classes.
- `--multi-release`: select the versioned entry when inspecting a multi-release JAR with the corresponding reference.

**Do not use `javap` to generate new class files.** It is a tool for observing compiled classes. When encountering unexpected bytecode, verify **the exact build output file** rather than inadvertently running the inspector in another directory.

### 7.2. Inspecting the Class File Directly to Avoid a Wrong CLASSPATH

~~~bash
javap -verbose out/ToolchainEvidence.class
~~~

or:

~~~bash
javap -verbose -classpath out ToolchainEvidence
~~~

On Windows, you can use `out\ToolchainEvidence.class`. If build directories contain multiple versions of a class, a command without `-classpath` might display a file from another CLASSPATH; when debugging, specify the artifact/path explicitly.

## 8. Reading Class-File Major/Minor Versions per the Java Virtual Machine Specification

According to the JVMS, a `.class` file begins with the **magic `0xCAFEBABE`**, followed by `minor_version` and `major_version`. Several common Java releases:

| Java SE | `major version` | Context |
| --- | ---: | --- |
| Java 8 | 52 | Legacy artifact |
| Java 9 | 53 | Modules introduced |
| **Java 10** | **54** | Current module topic |
| Java 11 | 55 | Target of many older systems |
| Java 17 | 61 | Example target in this lesson |
| Java 21 | 65 | JDK 21 |
| Java 24 | 68 | Compiler/inspector version in this test |
| Java 25 | 69 | Per JVMS Java SE 25 |

This table is for **reading artifacts**, not a recommendation to start new projects on JDK 8/9/10. Choose a runtime with active security support that matches project requirements.

### 8.1. `minor 65535` and Preview Features

In Java 12+ class formats, according to the JVMS, the minor version is normally **0** or **65535**; `65535` is associated with a preview-dependent class format and requires running on **the exact matching Java release with preview enabled**, rather than running automatically on any higher JDK. Therefore, the major version alone is important information, but it does not prove full runtime compatibility.

### 8.2. When a Class Is Newer Than the Runtime

A JVM older than the class target can throw:

~~~text
java.lang.UnsupportedClassVersionError:
  ... has been compiled by a more recent version of the Java Runtime
~~~

This is a typical message pattern **with class/runtime specifics omitted**, not the exact output of every JDK. Troubleshooting workflow:

1. Identify the actual runtime: `java -version` **where the application runs**.
2. Inspect the exact class file: `javap -verbose`.
3. Match major/minor against the target Java release.
4. Rebuild using `--release N` if the compiler supports it and source/dependencies are compatible, or upgrade the runtime to a suitable version.
5. Run tests on the target runtime. **Do not** edit two bytes in the class header to force compatibility.

## 9. Standalone Compiled and Runnable Java 17+ Example

The program `ToolchainEvidence.java` reads its own class header via a resource stream and checks the magic number, minor/major version, runtime feature version, and whether the compiler API is present in the runtime image. This is a **bytecode target** exercise complementing the CLI tool-version commands.

~~~java
import java.io.DataInputStream;
import java.io.InputStream;
import javax.tools.ToolProvider;

public final class ToolchainEvidence {
    public static void main(String[] args) throws Exception {
        String self = "ToolchainEvidence.class";
        try (InputStream stream = ToolchainEvidence.class.getResourceAsStream(self)) {
            if (stream == null) {
                throw new IllegalStateException("No class resource");
            }
            try (DataInputStream in = new DataInputStream(stream)) {
                int magic = in.readInt();
                int minor = in.readUnsignedShort();
                int major = in.readUnsignedShort();
                System.out.println("class-magic-ok=" + (magic == 0xCAFEBABE));
                System.out.println("class-minor=" + minor);
                System.out.println("class-major=" + major);
                System.out.println("compiled-for-java-17=" + (major == 61));
                System.out.println("runtime-at-least-17=" +
                        (Runtime.version().feature() >= 17));
                System.out.println("compiler-in-image=" +
                        (ToolProvider.getSystemJavaCompiler() != null));
            }
        }
    }
}
~~~

### 9.1. Compiling and Running on Linux/macOS

~~~bash
mkdir -p out
javac --release 17 -encoding UTF-8 -d out ToolchainEvidence.java
java -cp out ToolchainEvidence
javap -verbose -classpath out ToolchainEvidence
~~~

### 9.2. Compiling and Running on PowerShell

~~~powershell
New-Item -ItemType Directory -Force out | Out-Null
javac --release 17 -encoding UTF-8 -d out ToolchainEvidence.java
java -cp out ToolchainEvidence
javap -verbose -classpath out ToolchainEvidence
~~~

### 9.3. Exact Stdout Verified on OpenJDK 24

~~~text
class-magic-ok=true
class-minor=0
class-major=61
compiled-for-java-17=true
runtime-at-least-17=true
compiler-in-image=true
~~~

**Basis:** the code was compiled with `javac --release 17` and run on the **full JDK OpenJDK 24.0.2**. In a runtime-only image without the compiler API, `compiler-in-image` may be `false`; on a runtime older than 17, a major 61 file may fail to load before `main` executes.

### 9.4. Line-by-Line Explanation

- `class-magic-ok=true`: correctly read the magic bytes `CAFEBABE`.
- `class-minor=0`: the demo file does not use a preview class marker.
- `class-major=61`: Java 17 target class file.
- `compiled-for-java-17=true`: matches Java 17's constant `61`.
- `runtime-at-least-17=true`: the actual runtime has feature version ≥17.
- `compiler-in-image=true`: the compiler API is present in the tested runtime image; **it does not** prove that the `javac` CLI on `PATH` comes from the same installation.

### 9.5. Why Doesn't the Program Print `Runtime.version()` Directly?

The exact version varies depending on who runs it (17/21/24/25, update, vendor). The lesson uses boolean checks so stdout stays stable across full JDKs ≥17. When auditing is needed, you can print:

~~~java
System.out.println(Runtime.version());
System.out.println(System.getProperty("java.home"));
System.out.println(System.getProperty("java.vendor"));
~~~

This is only a **snippet to add inside a method**, not a standalone runnable program. Do not treat the author's environment version string as the expected output for the entire CI.

## 10. Separate Example: Newer Compiler Producing Java 10 Bytecode

Save source `TargetTen.java`:

~~~java
public class TargetTen {
    public static void main(String[] args) {
        System.out.println("release10-ok");
    }
}
~~~

With a JDK that **still supports target 10** (tested on `javac` 24):

~~~bash
mkdir -p out10
javac --release 10 -encoding UTF-8 -d out10 TargetTen.java
javap -verbose -classpath out10 TargetTen
java -cp out10 TargetTen
~~~

Observed class header output:

~~~text
minor version: 0
major version: 54
~~~

Program stdout:

~~~text
release10-ok
~~~

**What this proves:** `javac` 24 in the experiment produced a Java 10 target class with `--release 10`; `javap` reported major 54; the Java 24 runtime executed the class successfully. **It does not prove** that the application was tested on an actual Java 10 runtime. To ensure execution on a legacy target when required by a project, test on the target runtime and verify dependency compatibility per policy; using EOL JDK 10 for new environments is not recommended.

Not every newer compiler supports `--release 10`: Oracle `javac` only guarantees the supported release set listed in `javac --help`.

## 11. Locating Paths on Windows: PowerShell and CMD

In **PowerShell**:

~~~powershell
Get-Command java,javac,javap -All |
    Select-Object Name,CommandType,Source

where.exe java
where.exe javac
where.exe javap
~~~

`Get-Command -All` shows aliases/functions/applications and command sources; `where.exe` searches executables along the Windows `PATH`. In PowerShell, `where` can be an alias for `Where-Object`, so invoke **`where.exe`** explicitly. In CMD, `where java` also works.

On the Zulu OpenJDK 24 test machine, all three executables were found in the same `bin` directory under JDK 24.0.2. That is a local observation, not a guarantee that learners have the same path.

### 11.1. Why Can `PATH` Differ from `JAVA_HOME`?

`JAVA_HOME` is an **environment variable** typically pointing to the **JDK root directory**, whereas `PATH` determines which `java`/`javac`/`javap` command the terminal resolves first.

Suppose `JAVA_HOME` points to JDK 17, but `PATH` puts JDK 24's `bin` earlier; `java --version` may print 24. This is not inherently a JVM bug. An IDE or build plugin may also select a third JDK via its own configuration.

### 11.2. Running Tools Directly from `JAVA_HOME`

With a valid `JAVA_HOME`:

~~~powershell
$env:JAVA_HOME

& (Join-Path $env:JAVA_HOME 'bin\java.exe') --version
& (Join-Path $env:JAVA_HOME 'bin\javac.exe') --version
& (Join-Path $env:JAVA_HOME 'bin\javap.exe') -version
~~~

The PowerShell call operator `&` is important when paths contain spaces. Compare these results with invoking via `PATH`; if they differ, the discrepancy comes from **resolution/configuration**, not "a single Java program having two versions."

### 11.3. When `PATH` Has Multiple Candidates

Check `Get-Command ... -All`, `where.exe`, the presence of shims, Windows App Execution Aliases if any, shells opened before editing environment variables, and IDE-configured Java homes. Do not modify the system-wide `PATH` if only one project needs a specific JDK; prefer project/toolchain selection.

## 12. Checking Paths on Linux

~~~bash
command -v java
command -v javac
command -v javap
type -a java javac javap
~~~

`command -v` shows how the shell resolves a command name; `type -a` (on supported shells) lists candidates. `which` is an external utility and does not always reflect shell aliases/functions; use it alongside rather than as the sole source of truth.

A Linux distribution may use symlinks/alternatives. If GNU coreutils is available:

~~~bash
readlink -f "$(command -v java)"
readlink -f "$(command -v javac)"
readlink -f "$(command -v javap)"
~~~

`readlink -f` is common on Linux/GNU; do not assume it is portable default syntax on every macOS version. Compare the targets of all three symlinks to see whether they belong to the same JDK root.

### 12.1. Inspecting Environment Variables

~~~bash
printf '%s\n' "$JAVA_HOME"
printf '%s\n' "$PATH"
~~~

`JAVA_HOME` can be empty even when Java is installed and found via `PATH`. If using SDKMAN!, jenv, asdf, or a version manager, shims can switch the JDK per shell/project; inspect the actual resolved output rather than only reading config files.

## 13. Checking JDK Paths on macOS

~~~bash
/usr/libexec/java_home -V
~~~

This command lists JDKs/JVMs recognized by the macOS utility. If a matching JDK 17 is installed:

~~~bash
/usr/libexec/java_home -v 17
~~~

can return the selected JDK home path. There is no guarantee every machine has JDK 17 installed or that the utility will always return that version. You still need to run `command -v java` and `java --version` to see which executable the terminal actually picks; Homebrew/SDK managers may place symlinks/shims on `PATH`.

## 14. Checking the Actual Runtime from a Java Process

~~~bash
java -XshowSettings:properties -version
~~~

On supported JDKs, look for these values:

- `java.home`: where the running JVM actually sees Java home, not necessarily identical to `JAVA_HOME` in the shell.
- `java.version`: the runtime version string.
- `java.vendor`: the vendor.
- `java.vm.name`/`java.vm.version`: VM implementation/build.
- `os.arch`/`os.name`: runtime platform.

In Java code:

~~~java
System.out.println(System.getProperty("java.version"));
System.out.println(System.getProperty("java.vendor"));
System.out.println(System.getProperty("java.home"));
System.out.println(Runtime.version().feature());
~~~

This is a **snippet to place inside a method**. It verifies the JVM **running those lines of code**, not the `javac`/`javap` CLI that a terminal or build tool might choose.

### 14.1. Do Not Treat `java.home` as the Compiler Path

A runtime-only image can report a valid `java.home` while lacking a compiler/disassembler. Run `javac --version`/`javap -version` or inspect the actual toolchain image if compiling or disassembling is needed; do not infer tool availability from the property path alone.

## 15. Maven May Choose a Compiler Different from the JVM Running Maven

~~~bash
mvn -version
~~~

Typically this reports the **Maven version** and **the Java runtime used by the Maven process**. However, the Maven Compiler Plugin can use toolchains or another external executable for build tasks.

Example POM property:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
~~~

This is only **a configuration snippet placed inside a valid POM**, not a complete XML document. The release value should reflect the production target/support matrix.

When you suspect Maven is using the wrong JDK, check:

1. `mvn -version`: Maven's runtime.
2. Maven Compiler Plugin version / effective POM.
3. Maven toolchains settings if present.
4. Whether `maven.compiler.release`/plugin args are overridden by a profile or CI.
5. Build logs and the actual class files via `javap -verbose`.
6. The runtime executing actual integration tests.

**Mistake:** concluding "since `mvn -version` prints 21, every class is Java 21." A toolchain can compile to target 17 or use another compiler; ultimately you must inspect the artifact.

## 16. Gradle Has Its Own Java Toolchains

In a project using the Gradle Wrapper, on Linux/macOS:

~~~bash
./gradlew --version
./gradlew -q javaToolchains
~~~

On Windows PowerShell, you can use `.\gradlew.bat --version` and `.\gradlew.bat -q javaToolchains`. `--version` reports Gradle and the launcher/daemon JVM; it **does not guarantee** that every task's compiler uses the same JDK.

Gradle Kotlin DSL example:

~~~kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

With this toolchain, Gradle can choose JDK 17 for compilation even if the terminal's `javac --version` prints JDK 24. That may be the intended choice for the project target. When debugging, inspect `javaToolchains`, task configuration/logs, and output artifacts; do not rely solely on `./gradlew --version`. If a test task uses a different `JavaLauncher` than the compiler, verify it separately.

Official source: Gradle User Guide – Toolchains for JVM Projects.

## 17. IDEs Can Have Multiple Java Versions Simultaneously

IDEs such as IntelliJ IDEA, Eclipse, or VS Code Java often have several separate selections:

- Project SDK/JDK.
- Module language level.
- Compiler bytecode target.
- Maven runner runtime.
- Gradle JVM/daemon.
- Gradle toolchain for `JavaCompile`/`Test` tasks.
- Run/test configuration runtime.

Example valid scenario:

~~~text
Terminal java --version:         Java 24
Terminal javac --version:        Java 24
Gradle Java compile toolchain:   Java 17
IDE run configuration:           Java 21
Compiled class major:            61 (Java 17)
~~~

There is no contradiction if the project intentionally compiles for target 17 and runs on 21; **however**, to guarantee execution on Java 17, tests must run on an actual Java 17 runtime. Check the JDK selection for each task instead of treating a single "Project SDK 17" field as proof for the entire system.

### 17.1. Why Is a Clean/Rebuild Sometimes Necessary?

If `javap` reads a stale class still sitting in the output directory, the major header will not reflect the latest compiler flags. When permitted and diagnosing, run a clean build and inspect the new class output path. Do not delete caches or production artifacts when asked only to check versions.

## 18. Docker: Build Stage and Runtime Stage Can Use Different JDKs

A sample Dockerfile:

~~~dockerfile
FROM eclipse-temurin:21-jdk AS build
WORKDIR /app
COPY ToolchainEvidence.java .
RUN java --version && javac --version && javap -version
RUN mkdir -p out && javac --release 17 -d out ToolchainEvidence.java

FROM eclipse-temurin:21-jdk
WORKDIR /app
COPY --from=build /app/out /app/out
CMD ["java", "-cp", "out", "ToolchainEvidence"]
~~~

This is a **technical example**, not an optimized production Dockerfile or one executed in this lesson. The runtime stage still uses a full JDK so `compiler-in-image=true` in the sample works. In production, a hardened runtime-only image may be used; in that case, the compiler may not exist.

Verify versions inside the exact image:

~~~bash
docker run --rm eclipse-temurin:21-jdk java --version
docker run --rm eclipse-temurin:21-jdk javac --version
docker run --rm eclipse-temurin:21-jdk javap -version
~~~

These commands depend on Docker/image availability and access policies. Image tags can change builds over time; pin digests in CI when reproducibility is required. Do not use the **host's** `java -version` to conclude which Java version a container runs.

### 18.1. When a Container Lacks a Shell or `javap`

Distroless or minimal images may lack `sh`, `javac`, and `javap`. This is not necessarily an error. You can log runtime metadata at startup, run inspection during the build stage, or use approved debugging tools. Do not add a full JDK to a runtime image solely to inspect versions if unnecessary.

## 19. CI: Version-Check Pattern Without Option Mistakes

A POSIX script running in a **build environment with a full JDK**:

~~~bash
set -eu
printf '%s\n' '=== java ==='
command -v java
java --version

printf '%s\n' '=== javac ==='
command -v javac
javac --version

printf '%s\n' '=== javap ==='
command -v javap
javap -version
~~~

Use `set -e` to stop when a tool returns a non-zero exit code and `-u` to catch undefined variables. Avoid looping with `--version` over `javap`.

PowerShell:

~~~powershell
$ErrorActionPreference = 'Stop'

Get-Command java,javac,javap -All |
    Select-Object Name,CommandType,Source

& java --version
if ($LASTEXITCODE -ne 0) { throw 'java version failed' }

& javac --version
if ($LASTEXITCODE -ne 0) { throw 'javac version failed' }

& javap -version
if ($LASTEXITCODE -ne 0) { throw 'javap version failed' }
~~~

CI reports should record **exact version strings, paths, target release, class major/minor, build JDK, and runtime test JDK**. Do not leak secrets from environment variables or command lines into public logs.

## 20. Common Failure Scenarios

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `java` runs, `javac` missing | Runtime-only image, `PATH` missing compiler | Use an appropriate JDK/build toolchain |
| `javap --version` reports unknown option | `javap` does not support that long option | Use `javap -version` |
| `java -version` differs from `javac -version` | `PATH`, toolchains, alias/shim, multiple JDKs | Resolve each path and verify intent |
| `JAVA_HOME` differs from `java --version` | `JAVA_HOME` does not automatically update `PATH` | Check `PATH` order, invoke explicit JDK bin |
| `javap` shows class major newer than runtime | Artifact build target is too high | Fix target/build or use a suitable runtime |
| `UnsupportedClassVersionError` | Class version not supported by the JVM | Check class major + Java runtime |
| `--release 10` rejected by `javac` | JDK no longer supports the old target | Check `javac --help`, use a compatible compiler if required |
| IDE uses Java 17 but terminal uses Java 24 | IDE configures its own JVM | Check IDE project/build/run settings |
| Gradle/Maven builds wrong version despite correct shell `javac` | Plugin toolchain override | Check toolchain/task/effective build |
| `javap -verbose` does not show expected major | Reading stale class or wrong classpath | Point directly to the compiled artifact, rebuild if needed |
| Class major 61 runs on Java 21 | Valid compatibility | Still test business behavior |
| Tool version text differs by vendor | Different distribution/update/build | Verify exact JDK, API target, and runtime |
| Container image differs from laptop | Isolated filesystem/PATH/runtime | Inspect inside container/build stage |
| `java -version > file` creates empty file | Version is printed to stderr | Use `java --version` or `2>&1` |

### 20.1. A Compiler Differing from a Runtime Is Not Necessarily a Bug

If the compiler is 24, the runtime is 17, and `--release 17` is used, the setup may be intentionally designed to keep code Java 17 compatible. However, you **must** verify dependencies, release flags, and tests on a Java 17 runtime. If Java 24 features are used while compiling for target 17, `javac` will reject them — that is proper protection.

### 20.2. "`javap` Can Read the File" Does Not Mean the Runtime Can Run It

The inspector may support analyzing metadata/bytecode while the target JVM does not support the class target, lacks a dependency, or has incompatible runtime behavior. `javap` serves diagnostics, whereas **runtime tests** verify execution.

### 20.3. Do Not Edit Raw Major Version Bytes with a Hex Editor

Changing `61` → `54` in the header only alters the **format label**; it does not make Java 17 bytecode, language features, or API references compatible with Java 10. The right approach is to **recompile with the appropriate target** and run tests.

## 21. Standard Project Verification Workflow

1. Run `java --version`, `javac --version`, and **`javap -version`**.
2. Record the exit code of each command.
3. Resolve the **executable path** of all three tools.
4. Record `JAVA_HOME`, `PATH` order (with secrets redacted), and any toolchain manager in use.
5. Inspect `java.home`/`java.version` via runtime properties when needed.
6. Check `javac --help` to confirm the target `--release N` is supported.
7. Compile with `--release N` when compatibility with N is required.
8. Use `javap -verbose` to inspect class major/minor from **the exact output path**.
9. Check dependencies/JAR class targets, not just a single class.
10. Check Maven/Gradle compiler tasks/JDK toolchains if the build does not invoke the `javac` CLI directly.
11. Verify the runtime inside the actual **image/pod/production environment**.
12. Run unit/integration tests on the target runtime.
13. Record version/build/vendor/architecture, target release, and test output.
14. Do not misread stdout/stderr behavior as a missing tool.
15. Keep JDKs supported, and avoid using EOL JDK 10 just because the lesson discusses Java 10.

### 21.1. A Useful Report Format

~~~text
java executable:       absolute path resolved by shell
java runtime version:  exact java --version output
javac executable:      absolute path resolved by shell
javac version:         exact javac --version output
javap executable:      absolute path resolved by shell
javap version:         exact javap -version output
JDK vendor/build:      from runtime/version properties
compiler target:       --release 17
class file minor:      0
class file major:      61
runtime used in tests: exact deployed/test JDK version
~~~

These lines are **field names to populate from real data**, not a set of measurements expected on every machine. Do not log full file paths or usernames to public channels if they contain sensitive information.

## 22. Self-Check Questions with Answers

**Q1.** What does `java` do? — Launches a Java application/JVM in the selected runtime.

**Q2.** What does `javac` do? — Compiles Java source into class files.

**Q3.** What does `javap` do? — Inspects/disassembles class files; it does not run or compile source code.

**Q4.** What is the standard command to check the `javap` version? — **`javap -version`**.

**Q5.** Should `javap --version` be assumed to work by default? — No; the tested JDK 24 reported unknown option, and the manual documents `-version`.

**Q6.** How do `java -version` and `java --version` differ in output stream? — `-version` uses stderr, and `--version` uses stdout on the current Java launcher.

**Q7.** Is it wrong if `javac --version` prints 24 while the class major is 61? — No; compiler 24 can use `--release 17`.

**Q8.** What does class major 54 mean? — Class file targeting Java 10.

**Q9.** What does class major 61 mean? — Class file targeting Java 17.

**Q10.** What does class major 65 mean? — Class file targeting Java 21.

**Q11.** Does `javap -version` printing 24 mean the class it reads targets 24? — No; tool version differs from class target.

**Q12.** Why can `JAVA_HOME` differ from `java --version`? — Because `PATH`/aliases/shims/toolchains can select a different executable.

**Q13.** In PowerShell, should you use `where` or `where.exe`? — Use **`where.exe`** to invoke the Windows tool and avoid the `Where-Object` alias.

**Q14.** What is used on Linux to find Java executables? — `command -v java`, `type -a java`; resolve symlinks when needed with the OS-appropriate tool.

**Q15.** When is `--release` better than `--target` alone? — When you need to check both language and API compatibility with the target release within what `javac` supports.

**Q16.** Does `--release 17` guarantee all Java 17 runtime behavior? — No; Java 17 runtime integration tests and dependency checks are still required.

**Q17.** Does every JDK support `--release 10`? — No; check the supported releases of the actual compiler; success on JDK 24 is not a guarantee for every JDK.

**Q18.** Is it abnormal if `java` runs but `javac` does not exist? — Not necessarily; it may be a custom runtime image.

**Q19.** Does `ToolProvider.getSystemJavaCompiler()` returning true prove the shell `javac` belongs to the same JDK? — No; it only shows the compiler API is present in the runtime image.

**Q20.** How should `UnsupportedClassVersionError` be resolved? — Compare the runtime version and class major, rebuild for the appropriate target or run on a supported runtime, and test.

**Q21.** Is Maven `mvn -version` the compiler version? — No; it usually reports the Maven process JVM; plugins/toolchains can select another compiler.

**Q22.** Is Gradle `--version` the compiler target? — No; check Java toolchains, compiler tasks, and the produced artifact.

**Q23.** Can Docker build with JDK 21 and runtime with JDK 17 be valid? — Yes, if target/dependencies are compatible and tested on runtime 17.

**Q24.** Why specify `-classpath out` when using `javap`? — To avoid reading stale or unintended classes from the classpath.

**Q25.** Should you manually edit major bytes to run on an older JVM? — No; rebuild with the appropriate target.

**Q26.** What can `minor version 65535` indicate in modern Java? — A class depending on preview features, with corresponding runtime/release constraints.

**Q27.** Why record vendor/build? — The same feature release can differ in updates, security patches, and implementation details.

**Q28.** What does a trustworthy toolchain report require? — Tool versions, executable paths, compiler target, class major/minor, and runtime test version.

## 23. Official, Currently Applicable Documentation

1. [Oracle Java SE 25 – The java Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `java -version` (stderr), `java --version` (stdout), Java launcher options.
2. [Oracle Java SE 25 – The javac Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): `-version`/`--version`, `--release`, and API compatibility.
3. [Oracle Java SE 25 – The javap Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javap.html): `-version`, `-verbose`, `-c`, and classpath/inspection.
4. [Java SE 25 JVMS – Chapter 4, Class File Format](https://docs.oracle.com/javase/specs/jvms/se25/html/jvms-4.html): magic, major/minor, and class-file version compatibility.
5. [Java SE 17 JVMS – Chapter 4](https://docs.oracle.com/javase/specs/jvms/se17/html/jvms-4.html): table with Java 10 major 54 and Java 17 major 61.
6. [Oracle Java SE 17 – java launcher](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html): runtime launcher and version command on Java 17.
7. [Oracle Java SE 17 – javac](https://docs.oracle.com/en/java/javase/17/docs/specs/man/javac.html): `--release`, `--source`, `--target`.
8. [Oracle Java SE 17 – javap](https://docs.oracle.com/en/java/javase/17/docs/specs/man/javap.html): still-applicable disassembler options.
9. [Gradle User Guide – Toolchains for JVM Projects](https://docs.gradle.org/current/userguide/toolchains.html): distinguishing the Gradle JVM from `JavaCompiler`/`JavaLauncher`.
10. [Apache Maven Compiler Plugin – Set Compiler Release](https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-release.html): Maven property `maven.compiler.release`.
11. [Apache Maven Toolchains Plugin](https://maven.apache.org/plugins/maven-toolchains-plugin/): selecting JDK toolchains.
12. [Oracle Java SE 17 – Runtime.Version API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Runtime.Version.html): JVM runtime version/feature.
13. [Java SE 17 – ToolProvider](https://docs.oracle.com/en/java/javase/17/docs/api/java.compiler/javax/tools/ToolProvider.html): Java compiler availability in the runtime image.
14. [OpenJDK JEP 223 – New Version-String Scheme](https://openjdk.org/jeps/223): version strings starting in Java 9.
15. [OpenJDK JEP 322 – Time-Based Release Versioning](https://openjdk.org/jeps/322): release versioning starting in Java 10.
16. [Oracle Java SE 25 – JDK Tool Specifications](https://docs.oracle.com/en/java/javase/25/docs/specs/man/index.html): distinct roles of JDK tools.

**Final Summary:** To determine the versions of a JDK's tools, use **`java -version`/`java --version`**, **`javac -version`/`javac --version`**, and **`javap -version`**. To find exactly which tool is being invoked, check **PATH/JAVA_HOME/command resolution**; to verify an artifact's target, read **`javap -verbose`** and check `major version`; to verify actual execution, **test on the target runtime**. A newer JDK compiler can produce Java 10/17 bytecode when `--release` is still supported, without changing the version of `javac` or `javap`. With IDEs, Maven, Gradle, Docker, and CI, the terminal's three JDK tool versions **do not automatically represent** the entire build/deploy toolchain.
