# Java 7 — Choosing Features by Problem and Verifying with Small Programs

## Objectives

When facing a requirement, do not start by asking "What features does Java 7 have?". Identify the **problem to solve**, the **observable pass/fail conditions**, and the **cost of each option**, then select the exact feature needed. This lesson focuses on capabilities introduced in Java 7 that **remain useful on modern JDKs**: `try-with-resources`, NIO.2 (`Path`/`Files`), multi-catch, diamond operator (`<>`), `switch` with `String`, and several utilities for expressing data and processing CPU tasks.

The programs below run on **JDK 17 or later**; they use Java 7 constructs and APIs that remain supported. You do not need to install or operate an old JDK to learn this material.

After this lesson, you will be able to:
- Turn a vague requirement into feature-selection criteria: correctness, error handling, resource management, readability, and cost.
- Write a small program with clear inputs and expected output to test a hypothesis.
- Explain why a feature was chosen, when to avoid it, and how to recognize when a program merely "runs" without meeting requirements.

## 1. Choose by Problem, Not by Feature Name

| Actual need | Suitable feature | Benefit to verify | When to consider alternatives |
| --- | --- | --- | --- |
| Reading files, connections, or streams with a closing lifecycle | `try-with-resources` with `AutoCloseable` objects | `close()` is called on block exit, even when errors occur | Do not wrap objects holding no resources just to use the syntax |
| Reading, writing, creating, moving, or manipulating filesystem paths | NIO.2: `Path`, `Files` | Clear handling of paths, charsets, I/O errors; works with temp files | Do not assume operations will succeed solely from `Files.exists` |
| Two exception types that genuinely share the same recovery action | Multi-catch: `catch (A | B e)` | One shared handler branch without duplicating code | If different messages or actions are needed, write separate `catch` branches |
| Declaring nested generic structures | Diamond: `new HashMap<>()` | Reduces type repetition while remaining compiler-checked | Do not use raw types or assume generics are fully checked at runtime |
| Branching on a fixed set of strings | `switch` with `String` | Expresses finite choices with clear per-branch behavior | Watch out for `null` and case sensitivity; newer JDKs also have modern switch syntax |
| Expressing bit flags or long numbers readably | Binary literals `0b...` and underscores between digits | Value is unchanged while literals are easy to inspect visually | Do not add separators when they make the number's meaning less clear |
| Independently divisible CPU computation problems | `ForkJoinPool` | Can leverage multiple cores after measurement | Do not assume faster execution; do not default to it for blocking I/O or tiny tasks |

For example: "Read a UTF-8 file and count lines" leads directly to `Path`/`Files` and `try-with-resources`. Diamond or multi-catch are added only if the **specific problem** creates a need for them. Being able to use a syntax does not prove it is necessary.

### Five Questions Before Writing Code

1. **What inputs and outputs are correct?** For example: a file containing `alpha\nbeta\n` must have 2 lines.
2. **Which resources must be released?** File reader streams must close even on read errors; temp files must be cleaned up.
3. **Which errors have different meanings?** Missing files, unreadable files, and malformed data sometimes require distinct messages.
4. **Is performance measurement needed?** Optimize only after determining input scale and measuring the real bottleneck.
5. **Is there a simpler option?** Use standard APIs and the minimal syntax that satisfies the criteria before adding abstractions.

## 2. Verification Process Using a Small Program

For each choice, follow this cycle:

1. **Write a falsifiable hypothesis:** "If I use `try-with-resources`, the reader stream will close before the file is deleted."
2. **Pick normal, error, and boundary cases:** 2-line file, empty file, nonexistent file; valid config, non-numeric value, out-of-range value.
3. **Keep the experiment small:** one `.java` file, one `main`, temporary data created by the program; no database, web service, or external libraries.
4. **Write down expected output beforehand:** distinguish printed output from compile errors, exceptions, and runtime behavior.
5. **Compile, run, change one assumption at a time**, compare outputs, and explain differences.
6. **Draw a conditional conclusion:** which problem the feature solves and what limits apply; do not extrapolate from one small case into a production guarantee.

Run commands for each experiment (in the directory containing the file, with `javac` and `java` on `PATH`):

```bash
javac -encoding UTF-8 FileProbe.java
java FileProbe
```

Replace `FileProbe` with the class name of the corresponding experiment. The filename must match the `public class` name; run on JDK 17+.

## 3. Experiment A — NIO.2 + try-with-resources for UTF-8 Files

**Problem:** Read a text file, count lines, leave no reader stream open, and leave no temporary file behind after the experiment.

**Choice:** `Files.createTempFile`, `Files.write`, `Files.newBufferedReader`, and `try-with-resources`. `Path` represents the path; `Files` performs operations. The charset is specified explicitly so it does not depend on the machine's default encoding.

Save as `FileProbe.java`:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public final class FileProbe {
    public static void main(String[] args) throws IOException {
        Path file = Files.createTempFile("java7-probe-", ".txt");
        try {
            Files.write(file, "alpha\nbeta\n".getBytes(StandardCharsets.UTF_8));
            int lines = 0;
            try (BufferedReader reader =
                     Files.newBufferedReader(file, StandardCharsets.UTF_8)) {
                while (reader.readLine() != null) {
                    lines++;
                }
            }
            System.out.println("lines=" + lines);
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
```

Run:

```bash
javac -encoding UTF-8 FileProbe.java
java FileProbe
```

Output:

```text
lines=2
```

**What was verified:** `Files` reads/writes via `Path`; `BufferedReader` closes when exiting `try`; then `finally` cleans up the temp file. Adding another line to the data string should yield `lines=3`. Replacing the data with an empty string yields `lines=0`.

**Limitations:** `try-with-resources` only closes resources declared in the `try` header; it does not delete created files. I/O operations can fail due to permissions, disk space, paths, or devices. Always handle `IOException` according to the application's contract. For very large files, sequential reading as shown is better than loading the whole file just to count lines.

## 4. Experiment B — Multi-Catch When Handling Policies Truly Match

**Problem:** A quick checker verifies whether a config file contains a port number in the range `1..65535`. This tool's *own contract* states: both missing files and invalid values return `false`.

**Choice:** Read data with NIO.2 and combine `IOException` (read failure) and `NumberFormatException` (unparseable number) in **one** multi-catch, because both share the exact action of returning `false`.

Save as `ErrorPolicyProbe.java`:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public final class ErrorPolicyProbe {
    private static boolean validPort(Path file) {
        try (BufferedReader reader =
                 Files.newBufferedReader(file, StandardCharsets.UTF_8)) {
            int port = Integer.parseInt(reader.readLine());
            return port >= 1 && port <= 65535;
        } catch (IOException | NumberFormatException e) {
            return false;
        }
    }

    public static void main(String[] args) throws IOException {
        Path file = Files.createTempFile("port-probe-", ".txt");
        try {
            Files.write(file, "8080\n".getBytes(StandardCharsets.UTF_8));
            System.out.println(validPort(file));

            Files.write(file, "oops\n".getBytes(StandardCharsets.UTF_8));
            System.out.println(validPort(file));
        } finally {
            Files.deleteIfExists(file);
        }
        System.out.println(validPort(file));
    }
}
```

Run:

```bash
javac -encoding UTF-8 ErrorPolicyProbe.java
java ErrorPolicyProbe
```

Output:

```text
true
false
false
```

The three lines correspond to **valid data**, **non-numeric data**, and **a deleted file**. You can add boundary cases `0` and `65536` (both `false`), or `65535` (`true`).

**Decision point:** Multi-catch is appropriate **only because** the contract requires the identical response. If this were mandatory server configuration, collapsing "cannot open file" and "invalid value" into `false` could hide operational root causes. When different logs, messages, or recovery steps are needed, separate the `catch` blocks and preserve the original details.

Two exception types in the same multi-catch cannot have a parent–child relationship (e.g., `IOException` and `FileNotFoundException` cannot be combined because one is a subclass of the other). A multi-catch exception variable cannot be reassigned.

## 5. Experiment C — Checking Exceptions When Closing Itself Fails

**Problem:** If the main work throws an error and `close()` also throws an error, we must preserve the primary cause.

**Choice:** `try-with-resources` records errors thrown while closing resources as **suppressed exceptions** on the primary exception, rather than losing the work error.

Save as `SuppressedProbe.java`:

```java
public final class SuppressedProbe {
    static final class Resource implements AutoCloseable {
        @Override
        public void close() {
            throw new IllegalStateException("close failed");
        }
    }

    public static void main(String[] args) {
        try (Resource resource = new Resource()) {
            throw new IllegalStateException("work failed");
        } catch (IllegalStateException e) {
            System.out.println("primary: " + e.getMessage());
            System.out.println("suppressed: " + e.getSuppressed()[0].getMessage());
        }
    }
}
```

Run:

```bash
javac -encoding UTF-8 SuppressedProbe.java
java SuppressedProbe
```

Output:

```text
primary: work failed
suppressed: close failed
```

**Meaning:** The work failed first; `close()` was still called; the close error is retrieved via `getSuppressed()`. In real applications, when logging exceptions, preserve both the cause chain and suppressed exceptions. If multiple resources are declared in the same `try`, they are closed in reverse order of declaration.

Do not think of `try-with-resources` as handling all exceptions automatically. It **manages closing**; policies for catching, logging, retrying, or propagating errors to callers remain driven by the problem.

## 6. Experiment D — Diamond Operator to Reduce Generic Type Repetition

**Problem:** Store lists of scores keyed by group name while having the compiler catch insertions of the wrong data type.

**Choice:** Keep full types on variables and shorten object creation with `<>`. The diamond operator lets the compiler infer type arguments from context.

Save as `DiamondProbe.java`:

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public final class DiamondProbe {
    public static void main(String[] args) {
        Map<String, List<Integer>> groups = new HashMap<>();
        List<Integer> values = new ArrayList<>();
        values.add(7);
        groups.put("sample", values);
        System.out.println(groups.get("sample").get(0) * 2);
    }
}
```

Run:

```bash
javac -encoding UTF-8 DiamondProbe.java
java DiamondProbe
```

Output:

```text
14
```

**Falsification test:** Add `values.add("wrong");` and recompile. The compiler must report a type error because `values` is a `List<Integer>`. Revert that line so the program runs again. Generics enable compile-time checks; diamond **does not** alter algorithms, data structures, or runtime type erasure.

In real projects, variables are usually declared by interface (`Map`, `List`), while implementations (`HashMap`, `ArrayList`) are chosen based on ordering, lookup, and concurrency requirements; the `<>` notation does not determine those properties.

## 7. Other Options That Remain Valuable, Yet Not Defaults

- **`switch` with `String`:** Useful when a string selects one of a few clear branches (such as `"read"`, `"write"`). In traditional `switch` syntax, pay attention to `break`/`return` to prevent fall-through, case sensitivity, and `null` throwing `NullPointerException`. On modern JDKs, consider a `switch expression` when it makes intent clearer; do not force new code to use old constructs just because you are studying Java 7.
- **Binary literals and `_` in numbers:** `int mask = 0b0101_0000;` represents `80`, and `long budget = 1_000_000L;` makes one million easier to read. `_` is purely literal notation and does not change the value; it must be placed in valid positions between digits.
- **`ForkJoinPool`:** Fits certain divide-and-conquer algorithms with substantial CPU work that can be split and merged. Measure with representative data, inspect overhead, and check shared resource contention; never assume "parallel is always faster." For blocking I/O, choose an execution model based on I/O characteristics and the JDK in use.

## 8. Minimum Test Matrix for the Experiments

| Experiment | Input/variant | Expected | What it proves |
| --- | --- | --- | --- |
| `FileProbe` | `alpha\nbeta\n` | `lines=2` | Sequential reading and reader release |
| `FileProbe` | Empty string | `lines=0` | Loop termination condition |
| `FileProbe` | Add `gamma\n` | `lines=3` | Output depends on actual data |
| `ErrorPolicyProbe` | `8080` | `true` | Valid case |
| `ErrorPolicyProbe` | `oops` or missing file | `false` | Example's grouped error policy |
| `ErrorPolicyProbe` | `0`, `65535`, `65536` | `false`, `true`, `false` | Value range boundaries |
| `SuppressedProbe` | Both body and close throw exceptions | `work failed` primary, `close failed` suppressed | Error context preserved |
| `DiamondProbe` | Add `Integer` and compile | Prints `14` | Valid generic type |
| `DiamondProbe` | Add `String` to `List<Integer>` | Fails to compile | Catches type errors before running |

Writing tests in the "input → expected → observed" form helps learners separate **language/API behavior** from personal assumptions. If results differ from expectations, check preconditions, JDK version, data, OS, and error-handling policies before concluding the feature is broken.

## 9. Common Selection Mistakes and Fixes

1. **Choosing a feature because it is new or shorter:** Shorter code is not necessarily clearer; justify choices with concrete criteria ("closes resources even on error," "catches type mismatches at compile time").
2. **Using `Files.exists(path)` as a guarantee before operating:** Between checking and reading/writing, the file can change. Perform the operation and handle real errors.
3. **Omitting charset when handling text:** Accented/non-ASCII data can differ across environments. Pick a charset by contract, e.g., `StandardCharsets.UTF_8`.
4. **Collapsing all errors into one `catch`:** First ask whether callers need to distinguish missing files, permission errors, bad data, and programming bugs. Never catch `Exception` broadly to turn everything into fake success.
5. **Mistaking `try-with-resources` for automatic file deletion or transaction rollback:** It calls `close()` on eligible resources; deleting files, committing/rolling back, and handling errors still must be explicitly designed.
6. **Mistaking `<>` for making collections thread-safe:** Generics are type checking; synchronization, ordering, and performance depend on the collection type and access design.
7. **Seeing one fast run and claiming optimization:** Parallel processing requires sufficiently large data, repeated measurements, warm-up control, and fair comparisons.
8. **Testing only the happy path:** Every example should include at least one failure case and one boundary case to expose hidden assumptions.

## 10. Checklist for Applying to a Real Requirement

Before introducing a solution into a codebase, ensure you can answer:

- **Requirements:** What are the inputs/outputs, data constraints, errors to distinguish, and resources to close?
- **Choice:** Which exact risk does the feature address? Is there a simpler standard alternative?
- **Evidence:** Is there a small runnable program on the current JDK with run commands, expected results, and error/boundary cases?
- **Reliability:** Are I/O, charset, cleanup, exceptions, and type checks handled properly?
- **Scalability:** As data grows or concurrency increases, what needs measuring, testing, or redesigning?
- **Conclusion:** Why does this choice fit the **specific problem**, rather than merely being a Java 7 feature?

**Example of a solid technical conclusion:** "I chose `Path`/`Files` for file operations and `try-with-resources` to close the reader; tested with two lines, an empty file, and read failures. This meets sequential reading and resource-management requirements. If moving to huge files or complex formats, the input-processing strategy will need re-evaluation."

## Official Documentation for Reference

- [Oracle — Java SE 7 Language Enhancements](https://docs.oracle.com/javase/7/docs/technotes/guides/language/enhancements.html): identifies language features added in Java 7.
- [Java SE 17 — AutoCloseable](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/AutoCloseable.html): resource-closing contract in modern JDKs.
- [Java SE 17 — Files](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html): filesystem manipulation API, exceptions, and I/O behavior.
- [Java SE 17 — ForkJoinPool](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ForkJoinPool.html): execution model for divisible tasks.

The techniques used in this lesson remain meaningful on modern JDKs; practical adoption always depends on the behavior that must be demonstrated and the real-world constraints of the problem.