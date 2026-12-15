# Building CLI Utilities and Quick Experiments with Single-File Java Programs (Java 11+)

## What Will You Be Able to Do?

After this lesson, you can write a small Java utility, run it directly from a `.java` file, read command-line arguments, handle errors, quickly test Java APIs, and decide when to transition to a structured project. The main examples use **Java 11 or later** syntax and APIs; no Gradle, Maven, or external libraries are needed.

The lesson focuses on two practical scenarios:
- **Command-line utility:** read a UTF-8 text file and display numbered lines, optionally skipping blank lines.
- **Quick experiment:** verify a hypothesis about Java API behavior using a minimal program with clear output.

## 1. How Does a Single-File Source Program Work?

Since Java 11 (JEP 330), the `java` launcher can **compile and run source code directly**:

```bash
java LineViewer.java notes.txt --nonblank
```

When the argument is an existing source file with a `.java` extension, `java` enters *source-file mode*: it uses the compiler to compile the source code into memory, then runs the class containing the `main` entry point. Accordingly:

- The code is still **compiled, statically type-checked Java**, not an interpreted scripting language.
- You do not need a separate `javac` command for this small run; the launcher normally does not emit `.class` files of the source program into the current directory.
- Every launch still performs the appropriate compilation step; use a normal build when compiling, packaging, or running repeatedly at scale.
- Arguments **after the source file name** are passed into the program's `String[] args`.

You can write the standard entry point compatible with Java 11:

```java
public class HelloTool {
    public static void main(String[] args) {
        System.out.println("Hello from Java");
    }
}
```

Save it in `HelloTool.java`, then run:

```bash
java HelloTool.java
```

Output:

```text
Hello from Java
```

To run it, install **JDK 11 or newer**, open a terminal in the folder containing the file, and check `java -version`. In this lesson, we keep `public static void main(String[] args)` for Java 11 compatibility and easy progression into a conventionally compiled program.

### Comparing the Two Ways to Run

| Direct Source Execution | Separate Compile and Run |
| --- | --- |
| `java HelloTool.java` | `javac HelloTool.java`, then `java HelloTool` |
| Ideal for testing ideas or small utilities | Ideal when compiled artifacts, testing, and distribution are needed |
| Launcher compiles before running | Compilation and execution steps are separate |
| No need to manage `.class` files for this run | `javac` writes `.class` files to disk by default |

## 2. Complete Example: Quickly Viewing a Log or Notes File with Line Numbers

Suppose you need to inspect a log file, skip whitespace-only lines, and still know each original line's position. A small utility can be more practical than spinning up a whole application.

**File: `LineViewer.java`** — runs on Java 11+

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.InvalidPathException;
import java.nio.file.Path;

public class LineViewer {
    private static void usage() {
        System.err.println(
                "Usage: java LineViewer.java <file> [--nonblank]");
    }

    public static void main(String[] args) {
        if (args.length == 1 && "--help".equals(args[0])) {
            System.out.println(
                    "Usage: java LineViewer.java <file> [--nonblank]");
            return;
        }

        if (args.length < 1 || args.length > 2
                || args[0].startsWith("--")
                || (args.length == 2 && !"--nonblank".equals(args[1]))) {
            usage();
            System.exit(2);
        }

        boolean skipBlank = args.length == 2;

        try {
            Path path = Path.of(args[0]);
            try (BufferedReader reader =
                    Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
                String line;
                long lineNumber = 0;
                long shown = 0;

                while ((line = reader.readLine()) != null) {
                    lineNumber++;
                    if (skipBlank && line.isBlank()) {
                        continue;
                    }
                    System.out.println(lineNumber + ": " + line);
                    shown++;
                }

                System.out.println("Shown: " + shown);
            }
        } catch (IOException | InvalidPathException | SecurityException e) {
            System.err.println("Read failed: " + e.getMessage());
            System.exit(1);
        }
    }
}
```

**Prepare test data:** create `notes.txt` in the same directory, UTF-8 encoded, with these exact three lines (line 2 blank):

```text
alpha

beta
```

Run from terminal:

```bash
java LineViewer.java notes.txt --nonblank
```

**Exact stdout:**

```text
1: alpha
3: beta
Shown: 2
```

How it works:
1. `args[0]` is the path `notes.txt`; `args[1]` is the `--nonblank` option.
2. `Path.of(...)` converts the path string to a `Path`; `Files.newBufferedReader(...)` opens the file as UTF-8.
3. `readLine()` reads sequentially line by line without loading the entire file into a list; `lineNumber` increments even for blank lines to preserve original line numbers.
4. `String.isBlank()` (Java 11) identifies empty or whitespace-only strings according to Java's rules.
5. `try-with-resources` closes the reader both on normal completion and on errors.
6. `IOException`, `InvalidPathException`, and `SecurityException` are handled by printing to stderr and exiting with a non-zero status code.

Without `--nonblank`, the program also displays blank lines, with the corresponding output:

```bash
java LineViewer.java notes.txt
```

```text
1: alpha
2: 
3: beta
Shown: 3
```

The output above assumes `notes.txt` matches the sample. When the actual file differs, stdout changes accordingly.

### Testing Input Branches

```bash
java LineViewer.java --help
```

Stdout:

```text
Usage: java LineViewer.java <file> [--nonblank]
```

Commands with missing or invalid arguments (such as `java LineViewer.java` or `java LineViewer.java notes.txt --unknown`) print usage to **stderr** and exit with code **2**. Unreadable paths, nonexistent paths, or files without valid UTF-8 content enter the read-error branch, print `Read failed: ...` to **stderr**, and exit with code **1**; the error details after the colon depend on the OS/situation. Normal termination exits with code **0**. Codes 1 and 2 are conventions chosen by this example, not a mandatory mapping of the Java language.

**Paths with spaces:** wrap the path in double quotes so the shell passes it as a single argument:

```bash
java LineViewer.java "data/my notes.txt" --nonblank
```

This example is **read-only** and does not modify the input file. When building real data-processing utilities, prefer designs with `--help`, clear error messages, non-destructive input handling, and testing against empty files, large files, Unicode text, and paths with spaces.

## 3. Organizing a Small Utility for Maintainability

Even in a single file, separate three responsibilities:

1. **Input validation:** argument count and meaning; show usage if invalid.
2. **Task execution:** file operations, API calls, data transformations.
3. **Result/error reporting:** stdout for machine- or human-readable output; stderr for errors; exit codes so the shell knows whether it succeeded or failed.

In `LineViewer`, these parts stay in the same class because the scope is small. As logic grows, you can extract methods such as `parseArgs(...)` and `printMatchingLines(...)`, or add tests. Avoid creating lots of classes just for "enterprise" ceremony; equally, do not let `main` grow to hundreds of hard-to-test lines.

### Standard I/O and Large Files

- `System.out`: normal data/output; can be redirected to a file by the shell.
- `System.err`: errors and usage instructions when arguments are invalid.
- `StandardCharsets.UTF_8`: explicit encoding for file contents, preventing varying results due to a machine's default charset.
- `BufferedReader`: suited for sequential reading; far more memory-efficient than `Files.readAllLines(...)` for very large files.
- `Path.of(...)`: path API introduced in Java 11; catches invalid path errors before attempting to read.
- Do not print sensitive log data, access tokens, or personal information to stdout in shared utilities.

When a utility needs to parse many options, provide a stable output format for downstream systems, run continuous automated tests, manage complex external libraries, distribute to other users, or coordinate multiple components, consider a structured project with Gradle/Maven, tests, and packaging.

## 4. Quick API Experiments with a Standalone Java File

Many small questions do not warrant creating a full project: "How does `strip()` trim whitespace at the edges?", "Does `isBlank()` return `true` for a tab?", "Does this behavior hold on the JDK version I am using?".

**File: `ApiProbe.java`** (Java 11+)

```java
public class ApiProbe {
    public static void main(String[] args) {
        String raw = "  Java  ";

        if (!"Java".equals(raw.strip())) {
            throw new AssertionError(
                    "strip() returned an unexpected value");
        }

        if (!" \t ".isBlank()) {
            throw new AssertionError(
                    "isBlank() returned an unexpected value");
        }

        System.out.println("API checks passed");
    }
}
```

Run:

```bash
java ApiProbe.java
```

Exact stdout:

```text
API checks passed
```

Why is this a useful experiment?

- `String.strip()` and `String.isBlank()` are Java 11 APIs; the example needs no dependencies.
- Instead of merely printing values and guessing, the two conditions throw `AssertionError` if an assumption fails. Reaching the final message confirms both assertions held for the tested inputs.
- This experiment **does not replace a formal test suite**: it checks only two specific cases. To verify general behavior, test multiple inputs and write proper automated tests.
- Unlike Java's `assert` statement, `if (...) throw new AssertionError(...)` here **does not depend** on the `-ea` JVM flag to perform checks.

You can swap the body for another experiment on `HttpClient`, `Path`, collections, or streams; prefer reproducible inputs and avoid network calls, external data, or wall-clock time unless required by the hypothesis under test.

## 5. Understanding Launcher Argument Order

General syntax:

```text
java [JVM/launcher options] SourceFile.java [program arguments]
```

Example:

```bash
java -Xmx256m LineViewer.java notes.txt --nonblank
```

- `-Xmx256m` precedes **the file name**, so it is handled by the launcher/JVM.
- `notes.txt` and `--nonblank` follow **the file name**, so they are passed to `main(String[] args)`.
- If you put a JVM option like `-Xmx256m` after the file name, it becomes an application argument; the program does not treat it as JVM configuration.

When you need to check compilation against Java 11 source/APIs on a newer JDK that still supports level 11, run:

```bash
java --source 11 ApiProbe.java
```

`--source 11` sets the allowed language and API level during compilation in source-file mode. Future JDK releases may change the supported `--source` set; inspect `java --help` or `javac --help` on the installed JDK. For the programs in this lesson, `java ApiProbe.java` suffices on an appropriate JDK 11+.

### External Libraries and Classpath

Running directly from source **does not forbid** using classes from existing libraries. If your source depends on prepared JARs, pass `--class-path`/`-cp` before the source file name, for example:

```bash
java --class-path "lib/*" MyTool.java
```

This line only illustrates how to pass a classpath; `MyTool.java` and the JARs in `lib/` must actually exist for it to run. Source-file mode does not automatically download and manage dependencies like a build tool. When dependencies become complex, use a build tool to guarantee reproducible versions and execution.

## 6. Knowledge Updates for Modern Java

The foundational feature—**running `java File.java` directly since Java 11—remains supported**. Two later developments help prevent misconceptions about old limits:

- **Java 22 — JEP 458 (finalized):** the launcher can locate and compile related source files in a source directory tree when running an entry file. Therefore, claiming "modern Java launchers can strictly run only a single Java file" is inaccurate. Even so, this lesson uses **one file** to keep learning and utilities simple and Java 11-compatible.
- **Java 25 — JEP 512 (finalized):** supports compact source files and instance main methods, allowing very small programs to use a shorter entry-point syntax. This is an additional capability of modern JDKs. The regular class syntax and `public static void main(String[] args)` in both examples remain valid and need no conversion.

The extensions in Java 22/25 do not render the Java 11 style obsolete. When targeting multiple versions, choose syntax and APIs for the **lowest JDK you must support**; avoid accidentally copying Java 25-only examples into projects that must run on Java 11.

## 7. Choosing the Right Tool for Learning and Work

| Need | Appropriate Tool | Why |
| --- | --- | --- |
| Try an expression or a few interactive statements | `jshell` | Interactive REPL without creating a full source file |
| Quickly run a small utility with `main`, arguments, and file I/O | `java Tool.java ...` | Single command to compile and run from source |
| Control compilation and emit `.class`/artifacts | `javac` then `java` | Distinct compilation and execution stages |
| Applications with tests, dependencies, packaging, or CI | Gradle/Maven + JDK | Easier organization and reproducible builds |

No single tool is always better: choose based on scale and reproducibility needs.

## 8. Common Errors and Fixes

1. **Typing `java LineViewer` without compiling.** That runs a compiled class; to run source directly, use `java LineViewer.java`.
2. **Running in an environment without an appropriate JDK.** Check `java -version` and the terminal/IDE JDK. Source-file mode requires the JDK compiler tools.
3. **Placing JVM options after the file name.** The launcher passes everything after `LineViewer.java` to the application; move JVM options before it.
4. **Forgetting to check `args`.** Accessing `args[0]` when nothing is passed causes `ArrayIndexOutOfBoundsException`; the example validates inputs first.
5. **Omitting stream/reader closing.** Use `try-with-resources` to avoid leaking file handles on completion or error.
6. **Assuming every text file is UTF-8.** This utility **mandates UTF-8**. If inputs use another charset, choose and document the right charset; do not silently assume all inputs match.
7. **Using source-file mode as a build substitute for large programs.** The launcher is convenient for small tasks, but does not manage tests, dependency versions, packaging, or release pipelines.
8. **Confusing Java 11 limits with Java 22/25.** The feature has been extended; when writing documentation, state the release version of each capability rather than claiming old constraints apply to all JDKs.
9. **Trusting a single test run unconditionally.** One passing input only proves that single case; add invalid inputs, boundary cases, empty files, long files, and automated tests when code matters.

## 9. Practice Exercises for Self-Verification

After running both sample programs:

1. Create an empty `empty.txt` and predict the output of `java LineViewer.java empty.txt --nonblank`. Expected output: only `Shown: 0`.
2. Add a line containing only spaces to `notes.txt`, run with and without `--nonblank`, and observe how original line numbers are preserved.
3. Change the input path to a nonexistent file; check stderr and the exit code using your shell's command (PowerShell: `$LASTEXITCODE`; bash/zsh: `echo $?`).
4. Replace an assumption in `ApiProbe` with an intentionally false condition to observe `AssertionError`, then fix it back.
5. Extract the line-processing logic into a separate method inside the same `LineViewer.java` without creating a build project.

**Completion criteria:** you can explain which source is compiled, which arguments go into `args`, why resources are closed, how stdout and stderr differ, and when a small tool should graduate into a structured project.

## Official Documentation

- [OpenJDK JEP 330 — Launch Single-File Source-Code Programs](https://openjdk.org/jeps/330): foundation of the Java 11 feature.
- [Dev.java — Launching Simple Source-Code Programs](https://dev.java/learn/first-steps/first-java-code/launch-simple-source-code-programs/): running source programs, arguments, libraries, and multi-file extensions.
- [Oracle Java 25 — The java Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): launcher syntax and modern source-file mode.
- [OpenJDK JEP 458 — Launch Multi-File Source-Code Programs](https://openjdk.org/jeps/458): extension introduced in Java 22.
- [OpenJDK JEP 512 — Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512): simplified source files and entry points in Java 25.