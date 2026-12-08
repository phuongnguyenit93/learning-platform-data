# Reading `mvn --version` to Identify Maven, Java, and the Actual Environment

## 1. What Does This Command Tell You?

After installing Maven or opening a new project, run:

~~~bash
mvn --version
~~~

It can be shortened to `mvn -v`. The command prints information about **the Maven binary actually invoked in the current terminal**, **the Java Virtual Machine running Maven**, and **the operating system environment**. This is the first diagnostic step when a build command produces different results across a personal machine, IDE, CI, or a teammate's machine.

`mvn --version` does not require a `pom.xml` and does not compile, test, or package the project. Nor does it prove the project will build successfully: project JDK requirements, plugins, dependencies, and toolchain configuration must be checked separately.

> Important: run the command in **the exact terminal or environment where the issue occurs**. Output in Windows PowerShell, WSL, a container, an IDE terminal, and a CI job can differ even when they reside on the same physical machine.

## 2. Sample Output and How to Read Each Line

The following illustrative example omits the Maven distribution commit hash; versions and paths are hypothetical:

~~~text
Apache Maven 3.9.9
Maven home: /opt/apache-maven-3.9.9
Java version: 21.0.5, vendor: Eclipse Adoptium, runtime: /opt/jdk-21
Default locale: vi_VN, platform encoding: UTF-8
OS name: "linux", version: "6.8.0", arch: "amd64", family: "unix"
~~~

| Component | Practical meaning | When to check? |
| --- | --- | --- |
| `Apache Maven 3.9.9` | Version of the Maven executable running; actual releases usually include additional build/commit details. | When a plugin reports an unsupported Maven version or CI uses a different Maven than your local machine. |
| `Maven home` | Installation/distribution directory of the Maven instance currently running. | When multiple Maven versions exist, `PATH` points to the wrong one, or the wrapper uses its own distribution. |
| `Java version` | Version of the JVM used to **launch Maven**. | When a plugin requires a newer JDK, or Maven is running on a different Java version than expected. |
| `vendor` | JVM vendor, such as Eclipse Adoptium, Oracle, Amazon. | When you need to compare exact runtimes across environments. |
| `runtime` | Path to the Java runtime used by the Maven process. | When checking whether the actual JVM comes from the intended `JAVA_HOME`/JDK. |
| `Default locale` | Default JVM locale setting, affecting certain message/number/date formatting depending on the environment. | When logs differ in language or tool behavior depends on locale. |
| `platform encoding` | Default character encoding reported by the JVM on that platform. | When encountering Vietnamese character corruption or mismatched source/output encoding. |
| `OS name`, `version`, `arch`, `family` | Operating system and architecture as seen by the JVM. | When debugging OS-specific scripts, native libraries, or differences across Windows/WSL/Linux/containers. |

Do not confuse these paths:

- **`Maven home`** is where the running Maven installation lives, not the dependency cache directory.
- The local Maven repository is usually at `~/.m2/repository` by default and can be changed in `settings.xml`; `mvn --version` does not report the exact location of this repository.
- **`runtime`** belongs to the Java runtime running Maven; it is likewise neither the Maven directory nor the path to `pom.xml`.

The first two lines answer: *Which Maven is running and where is it located?* The Java line answers: *Which JVM is that Maven using?* The OS line determines: *In what environment is the command running?*

## 3. Distinguishing Java Running Maven, Compilation Java, and Target Version

This is the easiest distinction to confuse:

1. **JVM running Maven:** this is `Java version` in `mvn --version`.
2. **JDK used for compilation:** normally the Maven process's JDK, though it can differ when the project configures Maven Toolchains or a plugin invokes another compiler.
3. **Target Java bytecode/API version:** determined by project configuration, such as the `maven.compiler.release` property.

For example, `mvn --version` might report Java 21 while `pom.xml` contains:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
~~~

In this case, Maven **runs on Java 21** while the compiler is instructed to generate code compatible with **Java 17** when the Maven Compiler Plugin executes accordingly. Seeing Java 21 in `mvn --version` does not mean the project's bytecode will target Java 21.

If the project uses Maven Toolchains, Maven may run on one JDK while compilation tasks use another JDK. Reading `mvn --version` alone is **not sufficient to conclude** the final compiler JDK, `source`, `target`, or `release`. You must inspect `pom.xml`, toolchains configuration, and build task logs.

Nor should you assume a full compilation toolkit is present just because Maven launches. Also run:

~~~bash
java -version
javac -version
~~~

`java -version` reports the Java resolved by the shell's `java` command, and `javac -version` reports the compiler found by the shell. These outputs may differ from the JVM actually running Maven if `JAVA_HOME`, `PATH`, or launcher scripts are configured differently.

## 4. Checking the Exact Maven and Java Selected

### Linux/macOS (Bash or equivalent shell)

~~~bash
mvn --version
command -v mvn
command -v java
printf '%s\n' "$JAVA_HOME"
java -version
javac -version
~~~

`command -v` shows where the shell finds the command; `JAVA_HOME` shows the configured path, if set. Compare those paths against `Maven home` and `runtime` in the Maven output. On some systems, a command path may be a symlink, so it may not match the real installation directory verbatim.

### Windows PowerShell

~~~powershell
mvn --version
Get-Command mvn
Get-Command java
$env:JAVA_HOME
java -version
javac -version
~~~

To view all Maven/Java executables appearing in Windows `PATH`, you can use:

~~~powershell
where.exe mvn
where.exe java
~~~

In PowerShell, use `where.exe` to invoke the Windows utility; `where` without `.exe` is a different PowerShell alias. The tools above are **diagnostic** and do not modify environment variables on their own.

When multiple JDKs are installed side by side, check that `JAVA_HOME` points to the appropriate JDK root directory and `PATH` prioritizes the right `bin` directory. After changing system-level environment variables, open a new terminal and re-read `mvn --version`; an already open window may still retain old environment variables.

## 5. Global Maven and Maven Wrapper Do Not Necessarily Share the Same Version

A project can provide **Maven Wrapper** via `mvnw`/`mvnw.cmd` and `.mvn/wrapper/maven-wrapper.properties`. If a wrapper is present, check it directly inside the project directory:

~~~bash
./mvnw --version
~~~

The command above is for Linux/macOS when the script has execute permission. In Windows PowerShell:

~~~powershell
.\mvnw.cmd --version
~~~

Compare the output against `mvn --version`:

| Command | Maven being inspected |
| --- | --- |
| `mvn --version` | The Maven installation found by the shell via `PATH` or the environment's command resolution mechanism. |
| `./mvnw --version` / `.\mvnw.cmd --version` | The Maven distribution selected by the project's wrapper configuration. |

If the two commands display different versions or `Maven home` paths, that can be **intended behavior**. When investigating build errors in a project that uses a wrapper, run the wrapper command specified by the project for more consistent results across machines. On the first run, the wrapper may need network access to download the Maven distribution if it is not yet cached.

The wrapper manages the **Maven version**; it does not automatically ensure Maven uses the exact JDK required by the project. Therefore, still read both the `Java version` and `runtime` lines in the wrapper's output.

## 6. Common Error Scenarios

| Symptom | How to interpret | Where to check |
| --- | --- | --- |
| `mvn: command not found` on Unix or `'mvn' is not recognized` on Windows | The shell cannot find a global Maven command. | Check whether Maven is installed and in `PATH`, or use the project's wrapper if available. |
| `JAVA_HOME is not defined correctly` or invalid Java home message | The Maven script cannot locate Java as expected. | Check that `JAVA_HOME` points to a valid JDK/JRE directory as required by Maven, not directly to the `java` binary or `bin` directory; re-verify runtime. |
| `mvn --version` reports Java 17, but project/plugin requires Java 21 | The JVM running Maven is older than the plugin/build requirement. | Adjust the runtime environment for Maven and re-read `Java version`; check toolchains configuration if present. |
| `java -version` and `mvn --version` report two different Java versions | The shell's `java` command and the Maven launcher are selecting different runtimes. | Compare `JAVA_HOME`, `PATH`, `Get-Command`/`command -v`, and `runtime`. |
| External terminal works, IDE terminal or CI fails | Processes may use different environment variables, scripts, images, or JDKs. | Collect `mvn --version` from the exact failing IDE terminal/CI job and compare line by line. |
| `mvn --version` reports Linux even though you are on a Windows PC | The command may be running inside WSL, a container, or a remote Linux machine. | Check the shell, paths, and execution host; do not assume this is an error by default. |
| Vietnamese characters corrupted or source files wrongly encoded | Encoding/locale may differ, though `platform encoding` is only part of the evidence. | Check source encoding, compiler/plugin settings, and JVM; do not assume changing locale alone fixes everything. |

Some errors appear **before version information can even be printed**, for instance when Java is too old to start the Maven version in use. In that case, read the startup error message first and check Java independently with `java -version`; you cannot assume a Maven binary has started successfully.

## 7. Comparison Workflow When a Build Fails Between Two Environments

Suppose a build succeeds on a personal machine but fails in a CI job. Collect in **each environment**:

1. Output of `mvn --version` (or the wrapper command used by the project).
2. `java -version` and `javac -version` if a compiler is present.
3. Paths to the Maven/Java executables and `JAVA_HOME` (avoid dumping all environment variables if they contain sensitive data).
4. Relevant target Java configuration and Maven Compiler Plugin/Toolchains settings in the project.

Compare in order: **Maven version → Maven home → Java version/vendor/runtime → OS/arch/encoding → build configuration**. Not every line needs to be identical: certain differences in paths, OS, or vendor are acceptable. The goal is to pinpoint which difference explains the specific failure.

Example of an evidence-backed conclusion: "Personal machine runs Maven 3.9.9 on JDK 21, while CI runs Maven 3.9.9 on JDK 17; the plugin in use requires Java 21." With that evidence, the fix is to configure the JDK for the CI job and re-run `mvn --version` in that job to confirm; changing `maven.compiler.release` alone does not upgrade the JVM running Maven.

## 8. Retention Checklist

- `mvn --version` answers **which Maven, which Java running Maven, on which environment**.
- `Maven home` is not the dependency cache `~/.m2/repository`.
- `Java version` does not by itself determine the bytecode version or the JDK Maven Toolchains uses to compile.
- Check `mvn` and `mvnw` separately if the project has a wrapper.
- When environments differ, compare outputs directly inside the failing shell/IDE/CI; after any JDK or `PATH` change, verify again with the same command.