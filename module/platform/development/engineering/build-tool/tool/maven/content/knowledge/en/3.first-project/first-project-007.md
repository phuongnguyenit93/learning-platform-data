# Reading a Successful Maven Build Log and Finding the First Error

## Lesson Objective

When you run `mvn clean package`, Maven reads `pom.xml`, identifies the project and required plugins, executes the goals bound to each build lifecycle phase in order, and prints the results. The log is an evidence trail showing **how far Maven progressed**, **which step succeeded or failed**, and **what the first concrete, fixable error is**.

In this lesson, you will build a small Java 17 Maven project, read a `BUILD SUCCESS` run, intentionally introduce a Java error, read the `BUILD FAILURE` run, and fix it. The log blocks are **selected illustrative excerpts**, so they omit intermediate lines; filesystem paths, durations, download counts, and some plugin versions can differ between machines.

## 1. Preparing a Small Maven Project

You need JDK 17+ and Maven runnable from the terminal. If a project includes a Maven Wrapper, you can use `./mvnw` (Linux/macOS) or `.\mvnw.cmd` (Windows) instead of `mvn`. Commands in this lesson use `mvn`.

Check the tools:

```bash
java -version
mvn -version
```

In the output of `mvn -version`, pay attention to **Java version** and **Java home**: that is the JDK the Maven process uses; it may differ from the JDK you think is configured.

Directory structure:

```text
first-maven/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── example/
                └── Hello.java
```

Create `pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>example</groupId>
    <artifactId>first-maven</artifactId>
    <version>1.0-SNAPSHOT</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Create `src/main/java/example/Hello.java`:

```java
package example;

public class Hello {
    public static void main(String[] args) {
        System.out.println("Hello, Maven!");
    }
}
```

Both the filename and the public class name are `Hello`; package `example` matches `src/main/java/example/`. Setting `maven.compiler.release=17` requests Java 17-compatible output, but **does not install a JDK automatically**.

## 2. A Successful Build: Running the Command and Spotting Key Milestones

From the directory containing `pom.xml`, run:

```bash
mvn -B -ntp clean package
```

Explanation: `-B` enables batch mode for non-interactive environments; `-ntp` hides download progress bars; `clean` runs the lifecycle that cleans prior outputs; `package` runs the necessary phases up to packaging. With `packaging=jar`, Maven creates a JAR if every required step in the run succeeds.

Representative lines may look like this (intermediate parts omitted):

```text
[INFO] Scanning for projects...
[INFO] ------------------------< example:first-maven >------------------------
[INFO] Building first-maven 1.0-SNAPSHOT
[INFO] --------------------------------[ jar ]---------------------------------
[INFO] --- compiler:3.13.0:compile (default-compile) @ first-maven ---
[INFO] Compiling 1 source file with javac [debug release 17] to target/classes
[INFO] BUILD SUCCESS
```

How to read it:

1. **`Scanning for projects`**: Maven is locating the POM and loading project information.
2. **`example:first-maven`**: `groupId:artifactId` coordinates; check immediately to make sure you are not reading logs for the wrong project.
3. **`Building first-maven 1.0-SNAPSHOT`**: name and version of the artifact being built.
4. **`[ jar ]`**: the project's `packaging` type; this line **does not mean** the JAR has already been created.
5. **`compiler:3.13.0:compile (default-compile) @ first-maven`**: the `compile` goal of Maven Compiler Plugin 3.13.0 running for project `first-maven`.
6. **`Compiling 1 source file ... to target/classes`**: compiling one Java file and writing bytecode into `target/classes`.
7. **`BUILD SUCCESS`**: Maven completed the requested command without encountering a build-stopping error.

During a `package` run, the log usually also includes goals for processing resources, compiling tests, running tests, and building the JAR. For a sample project with no tests, messages such as `No tests to run` or `skip non existing resourceDirectory` **are not errors**. Maven may download plugins or dependencies on the first run; `Downloading from` and `Downloaded from` lines reflect normal progress when downloads succeed.

After the build, by Maven convention, check:

- `target/classes/example/Hello.class`: result of the compile step.
- `target/first-maven-1.0-SNAPSHOT.jar`: result of JAR packaging.

The Java program **does not run automatically** during `mvn clean package`. To verify `main`, run:

```bash
java -cp target/classes example.Hello
```

Exact program stdout:

```text
Hello, Maven!
```

Do not confuse the program's stdout line with Maven's `BUILD SUCCESS` line. The JAR in this example also does not declare `Main-Class` in its manifest, so `java -jar target/first-maven-1.0-SNAPSHOT.jar` is not automatically an appropriate way to run it.

## 3. Maven Log Structure to Recognize

| Line Type | Example | How to Interpret |
| --- | --- | --- |
| Startup | `[INFO] Scanning for projects...` | Maven starts reading the project. |
| Identification | `[INFO] Building first-maven 1.0-SNAPSHOT` | Which artifact is currently being processed. |
| Plugin/goal | `[INFO] --- compiler:3.13.0:compile (default-compile) @ first-maven ---` | Which specific step is executing. |
| Info | `[INFO] Compiling 1 source file` | Normal activity; not the final conclusion. |
| Warning | `[WARNING] ...` | Something worth reviewing, though it does not fail the build by default. |
| Error diagnostic | `[ERROR] ...` | Read the entire error block and context to find the root cause. |
| Conclusion | `BUILD SUCCESS` or `BUILD FAILURE` | Final outcome of the Maven execution. |

Goal line format:

```text
--- plugin-prefix:version:goal (execution-id) @ artifact-id ---
```

The prefix identifies the plugin, the version identifies the plugin version, `goal` identifies the action, `execution-id` identifies how the goal execution is bound to the build, and `artifact-id` identifies the module. For example, `compiler:3.13.0:compile (default-compile) @ first-maven` means **compilation** in project `first-maven`; errors right after this goal line suggest investigating Java code, JDK, or compiler configuration.

**`BUILD SUCCESS` only means the steps actually invoked all succeeded.** If the command was `mvn compile`, it does not prove tests ran or a JAR was packaged. With `mvn package`, tests might still be skipped if the project or command configured test skipping. Likewise, do not jump from `BUILD FAILURE` to assuming Java source is broken: the failure could be in dependencies, plugins, the POM, the JDK, or tests.

## 4. Creating Your First Compilation Error

Keep `pom.xml` unchanged. Change the contents of `src/main/java/example/Hello.java` to:

```java
package example;

public class Hello {
    public static void main(String[] args) {
        System.out.println(missingName);
    }
}
```

The variable `missingName` is undeclared. In the file formatted exactly as above, the variable name begins at **line 5, column 28** (1-based column numbering). Rerun the same command:

```bash
mvn -B -ntp clean package
```

Typical log excerpt on Linux; the leading path varies by machine:

```text
[INFO] --- compiler:3.13.0:compile (default-compile) @ first-maven ---
[ERROR] COMPILATION ERROR :
[ERROR] /home/user/first-maven/src/main/java/example/Hello.java:[5,28] cannot find symbol
[ERROR]   symbol:   variable missingName
[ERROR]   location: class example.Hello
[INFO] BUILD FAILURE
[ERROR] Failed to execute goal org.apache.maven.plugins:maven-compiler-plugin:3.13.0:compile (default-compile) on project first-maven: Compilation failure
```

Decoding from the root error:

- **Failed goal** is `compiler:compile`. Maven cannot proceed to create a new artifact in this build.
- **Failing file** is `Hello.java`; `[5,28]` indicates the line and column where `javac` hit an unresolvable symbol.
- **`cannot find symbol`**: the compiler cannot recognize the identifier at that location.
- **`symbol: variable missingName`**: the specific symbol is the variable `missingName`.
- **`location: class example.Hello`**: the class context being compiled.
- **`Failed to execute goal ... Compilation failure`**: Maven summarizing that the compiler plugin failed. This is not the specific place to edit.
- **`BUILD FAILURE`**: the overall outcome of the run, not the root-cause diagnosis.

For the same error, some versions or configurations may phrase log lines slightly differently; what matters is **filename + position + compiler message**.

## 5. An Effective Process for Finding the "First Error"

Distinguish three kinds of lines often mistaken for the "first error":

- **Error header**: `[ERROR] COMPILATION ERROR :` merely opens a diagnostic block.
- **Concrete cause**: `Hello.java:[5,28] cannot find symbol` with `variable missingName` is something you can directly fix.
- **Error summary**: `Failed to execute goal ...` and `BUILD FAILURE` tell you the run stopped, but by themselves do not tell you where to edit.

Practical step-by-step workflow:

1. **Check the end of the log** for `BUILD FAILURE` or `BUILD SUCCESS`; note the exact command that was run.
2. If failed, identify the goal/plugin running immediately before the diagnostic block and confirm the project (`@ first-maven`) is right.
3. **Scroll up to the diagnostic block**, then read top-to-bottom within that block to find the first line with actionable details: file/line/column, unresolved artifact name, failing test name, or plugin exception.
4. For multiple `[ERROR]` lines in one block, combine them into **one complete cause**. Do not count each `[ERROR]` line as an independent bug.
5. **Fix the first plausible root cause**, rerun the exact same command, and compare results. An earlier syntax error can cascade into several secondary errors below it; after fixing the first error, the error list may change.

"First error" here means **the first diagnostic specific enough to act on**, not literally the very first line tagged `[ERROR]`. If a failure occurs during dependency resolution before compilation, the resolution error may need to be addressed first; do not force every `BUILD FAILURE` into being a Java source error.

## 6. Fixing the Error and Rerunning

In `Hello.java`, replace the failing line with:

```java
System.out.println("Hello, Maven!");
```

The line above **is a replacement snippet inside `main`**, not a standalone Java program. The full program structure remains the same as in section 1. Run:

```bash
mvn -B -ntp clean package
java -cp target/classes example.Hello
```

Expected result: Maven prints `BUILD SUCCESS`; the `java` command prints `Hello, Maven!`. `clean` removes old build outputs in `target`, preventing you from confusing classes/JARs from an earlier build with outputs of the current run.

Before/after comparison:

| Reading the log | With missing `missingName` | After fixing |
| --- | --- | --- |
| `compile` goal | Starts and fails. | Completes successfully. |
| Diagnostic line | `cannot find symbol` at `Hello.java:[5,28]`. | Error is gone. |
| Final result | `BUILD FAILURE`. | `BUILD SUCCESS`. |
| Next step | Open source and fix undeclared variable. | Inspect artifact and run program. |

If a build fails, a leftover JAR from an earlier run **does not prove** the current build succeeded; always verify run status and artifact timestamps.

## 7. Other Errors and How to Locate Them in Logs

| Symptom | Issue Category | First Thing to Check |
| --- | --- | --- |
| `Non-parseable POM`, `Malformed POM` | Invalid POM/XML. | `pom.xml`, XML line/column, tags, and POM structure. |
| `Could not resolve dependencies`, `Could not find artifact` | Dependencies/repositories. | `groupId:artifactId:version` coordinates, network, mirrors, proxy, credentials, repositories. |
| `release version 17 not supported` | JDK running Maven does not support target release. | `mvn -version`, `JAVA_HOME`, toolchains/compiler. |
| `cannot find symbol` | Compiler cannot resolve variable, method, class, or import. | File, line/column, definition, and visibility scope. |
| `package ... does not exist` | Import/package or compile-classpath dependency. | Package/import and dependencies declared in POM. |
| `Tests run: ..., Failures: ...` or `There are test failures` | Tests ran but failed. | Test name, stack trace, `target/surefire-reports`. |
| `Unknown lifecycle phase` | Invalid Maven target. | Spelling of phase/goal on the command line. |
| `Failed to execute goal ...` | Plugin/goal failed (summary line). | Read the detailed error message **above** it. |

For tests, `Failures` are usually failed assertions, while `Errors` are typically exceptions or test execution errors. Either way, the final outcome can still be `BUILD FAILURE`.

A `[WARNING]` is not automatically the cause of failure. Conversely, a very long `[ERROR]` line near the end of the log is often just Maven's summary, while the more useful cause sits higher up. Avoid reflexively deleting `~/.m2/repository` or bumping plugin versions before identifying the root cause.

## 8. Saving Logs for Inspection and Sharing

When logs are long, preserve the **exact command** you ran and capture both stdout and stderr. In Bash:

```bash
mvn -B -ntp clean package > build.log 2>&1
```

`>` overwrites `build.log` from any prior run; use separate filenames if you need to compare runs. Then inspect the log for `BUILD FAILURE`, `[ERROR]`, `Failed to execute goal`, Java filenames, or dependency coordinates; most importantly, **read surrounding lines**, because errors often span multiple lines.

In PowerShell, when a project has a Maven Wrapper, the corresponding command is:

```powershell
.\mvnw.cmd -B -ntp clean package
```

If the project does not have a Wrapper but Maven is installed, use `mvn -B -ntp clean package`. Always use syntax appropriate for your current shell.

When standard diagnostics are not enough:

- `mvn -e clean package`: prints stack traces to help diagnose Maven/plugin errors.
- `mvn -X clean package`: enables detailed debug logging; useful for tricky repository, dependency, classpath, and configuration issues. Use only when needed because the output is huge and may expose sensitive environment details.
- `mvn -q clean package`: suppresses routine info logs, **not suitable for learning the build order** because many `[INFO]` lines are hidden.
- `mvn help:effective-pom`: inspects the effective POM after inheritance/profiles when suspecting configuration issues. This is a separate goal and does not replace reading the immediate error cause.

When sharing an error with teammates, include the command run, the log excerpt from the failing goal through the diagnostic lines to `BUILD FAILURE`, Maven/JDK versions, relevant files, and what you already tried. Never share secrets that might appear in debug logs.

## 9. Quiz to Test Log Reading

**Q1.** The log prints `[WARNING]` and ends with `BUILD SUCCESS`. Did the build fail?  
**Answer:** No. The build completed; you should still review warnings to see whether they pose future risks.

**Q2.** You see `[ERROR] Failed to execute goal ... Compilation failure` near the bottom, and `Hello.java:[5,28] cannot find symbol` above it. Where should you fix?  
**Answer:** Open `Hello.java` at line 5 and inspect the undeclared variable; `Failed to execute goal` is only a summary.

**Q3.** `mvn compile` prints `BUILD SUCCESS`. Can you conclude all tests ran and a new JAR was created?  
**Answer:** No. `compile` only runs up to the compile phase of the default lifecycle.

**Q4.** Maven reports `release version 17 not supported` even though Java is installed. What should you inspect?  
**Answer:** Check the JDK Maven actually uses via `mvn -version`, `JAVA_HOME`, toolchains, and compiler configuration.

**Q5.** `mvn clean package` prints `BUILD SUCCESS`, yet `Hello, Maven!` does not appear in the terminal. Why?  
**Answer:** Maven builds and packages the application; it does not invoke `main` by default. Run `java -cp target/classes example.Hello`.

## References

- [Apache Maven — Getting Started Guide](https://maven.apache.org/guides/getting-started/): build log examples, project layout, `target/classes`, and tests.
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): how phases `compile`, `test`, `package`, and `verify` relate to plugins/goals.
- [Apache Maven — CLI Options Reference](https://maven.apache.org/ref/current/maven-embedder/cli.html): `-B`, `-e`, `-X`, `-q`, and other command-line flags.

When reading an unfamiliar Maven log: **verify project and command → find the running plugin/goal → check BUILD SUCCESS/FAILURE → if failed, find the first actionable diagnostic → fix the root cause → rerun the same command**.
