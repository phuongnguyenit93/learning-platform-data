# Launching Source Code Directly with the `java` Launcher (Java 11+)

## 1. Purpose and Significance

Starting in **Java 11**, the `java` command supports **source-file mode** (launching source code directly): pass the path to a `.java` file to `java`, and the program is **compiled in memory and executed immediately** without needing to run a separate `javac` step beforehand.

```bash
java QuickReport.java
```

This is a capability of the **Java launcher**, introduced by **JEP 330** and **still supported in modern JDKs**. It is well suited for trying out APIs, demonstrating lessons, building small command-line utilities, and quickly running a simple program. The program is still compiled Java executed on the JVM; this is **not** a Java interpreter executing source code line by line.

Be sure to distinguish:

- `java QuickReport.java`: passes a **source file**; the launcher automatically compiles and runs it in source-file mode.
- `javac QuickReport.java` then `java QuickReport`: compiles into `.class` files on disk first, then runs the compiled class.
- `java QuickReport`: passes a **class name**, not a source file name; requires the class to already be compiled and locatable on the classpath/module path.

The feature was introduced for **a single source file in Java 11**; starting in **JDK 22**, **JEP 458** extends this mechanism so it can compile other dependent source files according to the source tree structure. When learning Java 11, start with a standalone single file like the example below.

## 2. Prerequisites and Syntax

You need **JDK 11 or later** with the bundled launcher and compiler tools. Check in the terminal:

```bash
java -version
javac -version
```

These two commands help confirm which JDK is being used. If the system has multiple JDKs, check the path of `java`/`javac` in `PATH` to avoid running the wrong version.

Common syntax:

```text
java [JVM/launcher_options] Path/To/FileName.java [program_arguments]
```

Examples:

```bash
java QuickReport.java Lan
java --source 11 QuickReport.java Lan
java -Xmx128m QuickReport.java Lan
```

- When an existing `.java` file is the first non-option argument to the launcher, `java` automatically recognizes **source-file mode**; `--source` is not required in ordinary cases.
- `--source 11` requests compiling the source against the **Java 11 language and API level** (when the running JDK still supports that source level). It **does not turn the current JVM into JVM 11** and does not replace testing the program on an actual JDK 11.
- Options for `java` such as `-Xmx128m` or `--source 11` are placed **before** the file name; values **after** the file name belong to the program's `String[] args`.
- If the file name does not end with `.java`, you must use `--source` to request source-file mode; this is an additional case and is not needed for basic lessons.

## 3. Complete Example: Running a Single File Containing Multiple Classes

Create the file **`QuickReport.java`** with the exact content below (Java 11+):

```java
public class QuickReport {
    public static void main(String[] args) {
        String name = args.length > 0 ? args[0] : "friend";
        System.out.println("Hello, " + name + "!");
        System.out.println("Sum: " + MathHelper.add(6, 7));
    }
}

class MathHelper {
    static int add(int a, int b) {
        return a + b;
    }
}
```

Open a terminal in the directory containing the file and run:

```bash
java QuickReport.java Lan
```

**Exact output:**

```text
Hello, Lan!
Sum: 13
```

Explanation:

1. `java` receives the path `QuickReport.java`, so it compiles the source using the source-file mode mechanism.
2. `QuickReport` is the **first top-level class** in the file and has the `public static void main(String[] args)` method, so it is the entry point of the program.
3. `Lan` appears after the file name, so `args[0]` equals `"Lan"`. When no name is passed, the program uses the default value `"friend"` and still runs normally.
4. `MathHelper` is declared **in the same source file**, so it can be compiled and used directly, even though it is not the launch class.
5. The launcher loads and executes the compiled classes. During this run in source-file mode, **no new `QuickReport.class` or `MathHelper.class` files are written to the working directory**.

You can also explicitly request the Java 11 source level:

```bash
java --source 11 QuickReport.java Lan
```

The command above produces the **same output** because the example only uses syntax and APIs available in Java 11.

> **Important rule:** If a source file has multiple top-level classes, the launcher selects the **first top-level class in the file** to launch. Do not place a utility class without `main` at the top of the file and assume the launcher will automatically find a class with `main` below. For clarity, place the class with `main` first.

## 4. Comparison with Traditional Compilation and Execution

After testing directly, if you need to generate `.class` files to keep or use in a build process, compile with `javac`:

```bash
javac --release 11 QuickReport.java
java QuickReport Lan
```

The output is still:

```text
Hello, Lan!
Sum: 13
```

For this example, `javac` creates `QuickReport.class` and `MathHelper.class` (one file per top-level class), and `java QuickReport Lan` runs the generated bytecode.

| Criterion | `java QuickReport.java Lan` | `javac QuickReport.java` then `java QuickReport Lan` |
| --- | --- | --- |
| Input to run | Path to the **source file** | Compiled **class name** |
| Compilation | Performed automatically by the launcher before running | Performed explicitly with `javac` |
| Generates `.class` files in working directory | No, for source code compiled in source-file mode | Yes, according to `javac` output configuration |
| When appropriate | Quick runs, testing snippets, small utilities | Projects needing artifacts, multi-step testing/builds, release pipelines |

Because source-file mode still needs to compile before every invocation, it can increase startup time compared to running precompiled bytecode. For large applications, complex dependencies, or release workflows, use a build tool such as Gradle/Maven following a real project structure.

## 5. Understanding the Source-File Mode Mechanism Correctly

### 5.1. Selecting the Execution Mode

When the command receives an existing `.java` source file at the position of the application to run, the launcher selects source-file mode. If you omit the extension:

```bash
java QuickReport Lan
```

the launcher treats `QuickReport` as a **class name**, not as `QuickReport.java`. This command will not succeed in a directory that only contains source code and does not yet have the corresponding `.class` file.

### 5.2. In-Memory Compilation and Error Handling

The launcher compiles the source code first, then loads the class and executes `main`. If the source code has syntax/type errors, the process stops with a compiler error message and a non-zero exit code; the `main` method is not invoked. Running with `java File.java` **does not skip Java's static type checking**.

A single source file can contain multiple auxiliary top-level classes. For Java 11–21, source-file mode **does not automatically locate and compile another `.java` source file just because that file sits next to the running file**; for Java 11 compatibility, place small helper classes in the same file, or use precompiled classes/libraries on the classpath.

**Update still applicable today:** Starting in **JDK 22**, **multi-file source programs** allow the launcher to locate and compile dependent source files in a source tree with paths matching their packages (JEP 458). This is an **extension**, not a built-in capability of Java 11. Therefore, you should not apply the conclusion "the launcher does not support multiple source files" to all modern JDK versions.

### 5.3. Entry Point and Class Naming

For Java 11-compatible code, use the traditional entry point:

```java
public static void main(String[] args)
```

In source-file mode, the first top-level class is treated as the launch class. Class selection **is not based on the file name**. Although the rule between a `public class` name and the source file name may be relaxed specifically for direct launching, you should still **name the file to match the `public` class** so the code stays clear and works with traditional compilation.

### 5.4. JVM Options, Program Arguments, and Classpath

Argument order is critical:

```bash
# The JVM receives the memory limit; the program receives args[0] = "Lan".
java -Xmx128m QuickReport.java Lan

# The string "-Xmx128m" is now a program argument, not a JVM option.
java QuickReport.java -Xmx128m
```

If the code uses precompiled external libraries, you can configure the classpath **before** the source file name, for example:

```bash
java --class-path "lib/*" QuickReport.java Lan
```

`lib/*` is a conventional example referring to JARs in the `lib` directory and is unnecessary for `QuickReport.java` because the example uses only standard Java. Only add a classpath when there are actual dependencies. Source-file mode does not automatically download dependencies from Maven Central or replace Gradle/Maven dependency management.

## 6. Common Errors and How to Fix Them

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `java QuickReport.java` is not recognized as a source file | Using a JDK older than Java 11 or invoking the wrong `java` on `PATH` | Check `java -version`, select JDK 11+ |
| `Could not find or load main class QuickReport` | Running `java QuickReport` before compiling or classpath has no `.class` | Switch to `java QuickReport.java` or compile with `javac` then run the class name |
| "main method not found" error | The first top-level class does not have a valid entry point | Put the class to run first and declare `public static void main(String[] args)` for Java 11 compatibility |
| Cannot find class defined in adjacent `Helper.java` file | JDK 11–21 does not automatically compile dependent source files in this mode | Merge small helpers into the same file or precompile dependencies; with JDK 22+, multi-file source mode can be used with proper layout |
| `.java` file found, but syntax or type error occurs | The launcher still has to compile before running | Fix the compiler error at the reported line; try `javac` if you want clearer error output |
| `--source` or `-Xmx` passed after the file name | Arguments after the file name are passed into `main(String[] args)` | Move launcher options before the file name |
| Using `--source 11` fails on newer syntax/API | Compilation level is constrained to Java 11 | Use Java 11 syntax/API or adjust the source level according to requirements and JDK support |
| No `.class` files appear after `java File.java` | This is normal behavior of source-file mode | Use `javac` if you want bytecode emitted to disk |

**Environment note:** For JDK 11 on operating systems with different character encoding configurations, source files containing non-ASCII characters may require encoding adjustments. The example above uses ASCII strings so it runs consistently on Windows, macOS, and Linux terminals.

## 7. Applying This to Learning and Development

- **Learning Java/testing APIs:** create a file with `main`, run `java File.java`, and observe the output. Edit the source and run it again immediately; there is no need to delete `.class` files because source-file mode does not create them.
- **Small command-line tools:** accept arguments via `String[] args`, validate the argument count before accessing them, and print the result. For code needing complex dependencies, multi-package organization, automated tests, and packaging, transition to a project structure with a build tool.
- **When Java 11 compatibility checks are needed:** try `java --source 11 File.java` on a JDK supporting this source level and run verification on a real JDK 11 if JDK 11 is the target runtime. The `--source` option controls compilation and does not fully simulate JDK 11 runtime/JVM differences.
- **When reading newer guides:** recognize that Java 22+ includes the multi-file source mode extension; the Java 11 example in this lesson intentionally keeps all required classes in **one file** to stay consistent with the topic.

## 8. Self-Check

Using the `QuickReport.java` file from Section 3, try:

```bash
java QuickReport.java
java QuickReport.java Minh
```

Corresponding output of the first command:

```text
Hello, friend!
Sum: 13
```

Output of the second command:

```text
Hello, Minh!
Sum: 13
```

Question: what happens if you change `java QuickReport.java Minh` to `java QuickReport Minh` in a directory containing only the source file? **Answer:** when no `.class` is available, the launcher cannot find the `QuickReport` class; add `.java` to launch the source file, or run `javac` first.

## 9. Key Takeaways

**`java File.java [args]`** is the direct source-code launch command supported from Java 11 onward: the launcher compiles in memory, selects the first top-level class as the entry point, and passes arguments after the file name to `main`. When bytecode saved to disk is needed, use `javac`. When using JDK 22+, keep in mind that the mechanism has been extended to run programs spanning multiple dependent source files.

**Official documentation:** [JEP 330 — Launch Single-File Source-Code Programs](https://openjdk.org/jeps/330); [Oracle Java launcher — Using Source-File Mode](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html#using-source-file-mode-to-launch-source-code-programs); [JEP 458 — Launch Multi-File Source-Code Programs](https://openjdk.org/jeps/458).