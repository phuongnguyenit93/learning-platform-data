# Selecting the Source Language Level Based on the Active Compiler

## 1. Context: Running a Java Program Directly from a Source File

Starting in **Java 11** (JEP 330), the `java` command can **compile a source file in memory and run it immediately** (*source-file mode*):

```bash
java Hello.java
```

This is a convenient way to run examples, exercises, small command-line utilities, and source-file-based programs. Given a `.java` file, the launcher automatically recognizes source-file mode. You do not need to run `javac` first, and normally no `.class` files are written to disk from this direct run.

However, **the syntax and APIs allowed depend on the source level supported by the active JDK's compiler**. By default, the launcher uses the language level of the current JDK; if you want to check or restrict compilation to a specific Java version, specify `--source N`:

```bash
java --source 11 Hello.java
```

Lesson objectives: know how to identify the JDK actually being invoked, choose an appropriate `N`, interpret errors when code uses newer features, and distinguish direct execution from producing compiled artifacts for distribution.

## 2. What Does `--source N` Mean in Source-File Mode?

General syntax:

```text
java [options] --source N Path/To/FileName.java [program_arguments...]
```

- `java` is the **launcher** that invokes an integrated compiler to compile the source file before executing it. The launcher version in use is the one printed by `java -version`.
- `--source N` selects the **source language version** for parsing/compiling the code; in **source-file mode**, it also makes the compiler apply behavior equivalent to `--release N` to **restrict public APIs to JDK N**.
- `N` is the **Java version number** (such as `11`, `17`, `21`), not a file name, operating system version, or argument to `main`.
- `N` **must be among the version levels supported by the current JDK**. You cannot run a Java 11 launcher and expect it to compile Java 17 syntax with `--source 17`. Conversely, newer JDKs may drop support for certain very old levels; always verify on the specific JDK.
- `Path/To/FileName.java` is the source file to run; arguments **after the file** are passed to `main(String[] args)`. Launcher options such as `--source` must precede **the file**.

The command `java --source 11 Hello.java` can be executed by a launcher newer than JDK 11 if that JDK still supports level 11. It **does not turn the running runtime into JDK 11**: execution still happens on the JVM of the `java` command you invoked. Compiling against Java 11 APIs/source level is a compile-time compatibility check; if the product must actually run on JDK 11, test it on a JDK 11 environment.

When `--source` is omitted:

```bash
java Hello.java
```

the launcher defaults to the **version of the running JDK**, rather than inferring the project's intended compatibility target. Thus, this shorter command works for code that only needs to run on the current JDK, but lacks explicitness when a lesson or project requires a specific language level.

## 3. Identifying the Compiler/Launcher Your Environment Actually Uses

Open a terminal and run:

```bash
java -version
javac -version
javac --help
```

- `java -version`: tells you which launcher/JVM is being invoked. **This is the most important command when using `java --source N ...`**, because this launcher performs the compilation in source-file mode.
- `javac -version`: tells you the standalone compiler used by `javac ...`; it may differ from `java` if `PATH`/`JAVA_HOME` is inconsistent.
- `javac --help`: shows supported values for `--source` and `--release` on the available toolchain. Valid values depend on the JDK version; do not memorize a fixed list for every machine.

If multiple JDKs are installed, check the executable paths: in Windows PowerShell you can run `Get-Command java` and `Get-Command javac`; in Command Prompt use `where.exe java` / `where.exe javac`; on Linux/macOS use `command -v java` / `command -v javac`. When certainty is needed, invoke the absolute path to `bin/java` and `bin/javac` of the desired JDK directly.

**Do not assume `java` and `javac` always point to the same JDK.** For example, a terminal could use a Java 17 launcher while `javac` invokes Java 21. Choose `--source` for the **command actually being executed**, not merely based on which JDKs are installed or configured in your IDE.

## 4. Workflow for Choosing Source Level N

1. **Identify compatibility requirements.** If an exercise requires Java 11, choose `11`; if the program is allowed to use Java 17 features, you can choose `17` on a supporting JDK. Do not bump to the highest version just because a newer JDK is installed.
2. **Check the JDK executing the command.** For `java --source`, check `java -version`; when using `javac --release`, check `javac -version`.
3. **Ensure level N is supported.** A compiler cannot understand syntax from a version newer than itself, and may no longer support a very old level. If the required level is unsupported, select a JDK compatible with that level; do not silently alter the compatibility requirement.
4. **Check both syntax and APIs.** A file might use Java 11 syntax yet call an API introduced only in Java 17. In source-file mode, `--source 11` enforces both Java 11 language rules and Java 11 API boundaries.
5. **Run on the target runtime when operational readiness matters.** Passing a source-level check does not replace testing the environment, libraries, configuration, and runtime behavior.

| Need | Common Command | Meaning |
| --- | --- | --- |
| Quickly test a source file with the current JDK's capabilities | `java Demo.java` | Uses the default level of the active launcher. |
| Run a source file constrained to Java 11 | `java --source 11 Demo.java` | Compiles in memory against Java 11 language/API and runs on the active launcher's JVM. |
| Run a source file constrained to Java 17 | `java --source 17 Demo.java` | Requires a JDK supporting level 17; allows Java 17 features/APIs. |
| Emit Java 11-compatible `.class` files for later use | `javac --release 11 Demo.java` | Compiles `.class` files with Java 11 language, API, and bytecode target. |
| Run an already compiled class | `java Demo` | Runs class `Demo` from the classpath; does **not** select source-file mode. |

## 5. Complete Example: Running a Source File Under Java 11

Create **`SourceChoiceDemo.java`** with the following content:

```java
public class SourceChoiceDemo {
    public static void main(String[] args) {
        var word = "Java";
        System.out.println(word.repeat(2));
        System.out.println("args=" + args.length);
    }
}
```

The program uses `var` for a local variable (valid since Java 10) and `String.repeat(int)` (available since Java 11), making it suitable for the **Java 11** level. `args` receives arguments placed after the source file name.

Run directly using a JDK that supports source level 11:

```bash
java --source 11 SourceChoiceDemo.java one two
```

**Expected output:**

```text
JavaJava
args=2
```

Explanation:
- `--source 11` instructs the compiler to use Java 11 source and APIs.
- `SourceChoiceDemo.java` is the file for the launcher to compile in memory and run.
- `one` and `two` are two arguments passed to `main`; hence `args.length` equals `2`.
- The code runs directly from the source file; there is no manual `javac` step.

You can run `java SourceChoiceDemo.java one two` if you want the current JDK's default level, but that command **does not verify** that the code is compatible with Java 11.

If you want to save class files to run again later, compile separately:

```bash
javac --release 11 SourceChoiceDemo.java
java SourceChoiceDemo one two
```

Those two commands produce `SourceChoiceDemo.class` and then run the compiled class. When running from another directory, configure the classpath (e.g., `java -cp out SourceChoiceDemo` if compiled with `javac -d out ...`). In the minimal same-directory case, no explicit `-cp` is required. The program output remains the two lines above. To verify real execution on Java 11, use a Java 11 JVM in your test environment.

## 6. If You Select a Source Level Lower Than What the Code Uses

The compiler enforces **two groups of constraints**: the language syntax of the selected version, and the public APIs present in that version. They can produce different errors.

### 6.1. Newer Language Syntax Is Rejected

Create **`SwitchDemo.java`**:

```java
public class SwitchDemo {
    public static void main(String[] args) {
        int day = 2;
        String label = switch (day) {
            case 1 -> "Mon";
            case 2 -> "Tue";
            default -> "Other";
        };
        System.out.println(label);
    }
}
```

A *switch expression* in this form has been a stable language feature since **Java 14**, so Java 11 does not recognize this syntax. On a JDK supporting level 17, the following command succeeds:

```bash
java --source 17 SwitchDemo.java
```

Output:

```text
Tue
```

However:

```bash
java --source 11 SwitchDemo.java
```

will fail with a **compilation error**, with a message similar to `switch expressions are not supported in -source 11`; the exact wording may vary by JDK. This is not a runtime `switch` error; the program is rejected **before running**. If Java 11 remains the target, rewrite it using Java 11 syntax such as a traditional `switch` statement; if Java 17 is acceptable, choose level 17 and a corresponding JDK.

### 6.2. Valid Syntax, but API Does Not Yet Exist at the Selected Level

Create **`ApiDemo.java`**:

```java
public class ApiDemo {
    public static void main(String[] args) {
        byte[] bytes = {10, 11};
        System.out.println(
            java.util.HexFormat.of().formatHex(bytes)
        );
    }
}
```

`java.util.HexFormat` is an API introduced in **Java 17**. On a JDK supporting level 17:

```bash
java --source 17 ApiDemo.java
```

Output:

```text
0a0b
```

However, `java --source 11 ApiDemo.java` will refuse to compile because `java.util.HexFormat` is not found in Java 11's API surface. Even though the underlying compiler belongs to a newer JDK, source-file mode with `--source 11` still restricts APIs to level 11.

This is why you should not check only whether the code uses `var`, lambdas, or newer `switch` syntax. **Compatibility also depends on which Java SE/JDK libraries the program calls.**

## 7. Distinguishing `java --source`, `javac --source`, and `javac --release`

The flag `--source` appears in both commands, but **they must not be treated as identical workflows**:

| Command | Scope of Control | Result |
| --- | --- | --- |
| `java --source 11 Demo.java` | Source-file mode: selects source 11; the compiler implicitly applies constraints equivalent to `--release 11` during source compilation. | Compiles in memory and runs immediately on the current JVM. |
| `javac --source 11 Demo.java` | Selects Java 11 **syntax rules** for the `javac` compiler. | Produces `.class`; **`--source` alone does not guarantee** Java 11-compatible APIs and bytecode. |
| `javac --release 11 Demo.java` | Selects Java 11 syntax, API version, and bytecode target. | Produces `.class` suited for a Java 11 release target. |
| `javac Demo.java` | Uses the current `javac` defaults. | Produces `.class` at the current compiler's default target. |
| `java Demo` | Runs the compiled class named `Demo`. | Does not compile `Demo.java` in source-file mode. |

When **releasing software to run on an older JDK than the build JDK**, prefer `javac --release N` or the equivalent configuration in Maven/Gradle. Using only `-source N -target N` may fail to restrict APIs to the target Java version; `--release` avoids that pitfall.

For **quick execution of a source file**, use `java --source N file.java`. Even though the `--source` spelling matches, here the launcher compiles according to the corresponding release. Do not generalize the `javac` difference to assume `java --source 11` still freely allows newer APIs from the active JDK.

## 8. Compatibility Does Not Mean Switching the JVM Version

Suppose your machine uses a **Java 21 launcher**, and the Java 11 sample runs with `java --source 11 SourceChoiceDemo.java`. In that case:

- The compiler runs in a mode accepting Java 11 syntax/APIs during source compilation.
- The executing JVM is still **Java 21**, because `--source` does not install, download, or switch the launcher to Java 11.
- Running successfully on JVM 21 **does not independently prove** the application behaves identically on JVM 11 with its full environment.
- For `.class` files built with `javac --release 11`, the bytecode targets Java 11; however, dependent libraries, configuration, and actual runtime testing still matter.

If you are using a Java 11 launcher and need Java 17 syntax, `--source 17` cannot upgrade the compiler. Use a sufficiently new JDK and choose the matching source level. If compatibility with Java 11 is mandatory, instead of bumping `N` to silence syntax/API errors, adjust the code to capabilities available in Java 11.

## 9. Argument Ordering and Common Errors

### Launcher Options Must Precede the File Name

**Correct:**

```bash
java --source 11 SourceChoiceDemo.java one two
```

**Wrong for selecting the source level:**

```bash
java SourceChoiceDemo.java --source 11
```

In the second command, `--source` and `11` appear **after the file name**, so they are passed to `main(String[] args)` as program arguments; they **do not set** the source level. With `SourceChoiceDemo`, the program still sees two arguments and prints `args=2`, which easily misleads beginners.

### Distinguishing File Paths from Class Names

`java Demo.java` is source-file mode; `java Demo` looks for the compiled class `Demo`. Without `Demo.class` (or with the wrong classpath), `java Demo` can report that the main class could not be found. Decide clearly whether you want to **run source** or **run a compiled class**.

For files without a `.java` extension, the form `java --source N script-name` also activates source-file mode, provided `script-name` is a valid source file and the JDK supports level `N`. This is used when treating a source file like a script; there is no need to rename files in normal cases just to practice `--source`.

### Reading Error Messages to Choose the Right Fix

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Level `N` reported as unsupported | `N` is higher than or outside the list of versions supported by the active compiler. | Check `java -version`, `javac --help`; use a JDK that supports the required level. |
| `switch expressions are not supported in -source 11` | Code uses syntax newer than Java 11. | Rewrite using Java 11 syntax or raise the source level/environment if permitted. |
| `cannot find symbol: HexFormat` when selecting 11 | Java 17 API is not part of Java 11 APIs. | Choose an alternative API present in Java 11 or intentionally update the version requirement. |
| `Could not find or load main class Demo` | Invoked `java Demo` without a matching class/classpath. | Use `java Demo.java` to run source or compile first and then run `java Demo`. |
| `java -version` and `javac -version` differ | `PATH`/`JAVA_HOME`/terminal configuration points to different JDKs. | Check the actual executable paths and invoke the intended JDK. |
| Runs on a new JDK but fails on the target JDK | Target APIs, bytecode, libraries, or runtime environment were not fully verified. | Use `javac --release N` when building and test on the target JDK. |

Do not expect `--source` to manage dependencies, classpath, JAR packaging, or project configuration. When a task requires release builds or multiple modules, use a proper build process; `java --source` is primarily for quick execution and checking source code against a chosen level.

## 10. Self-Check Exercises

**Scenario A.** You are using a Java 21 launcher, but your assignment must comply with Java 11. How should you run it?

```bash
java --source 11 SourceChoiceDemo.java
```

Explanation: you request the Java 11 language/API level during source compilation. The running JVM is still Java 21; if you need proof of execution on Java 11, test separately on a Java 11 runtime.

**Scenario B.** You want to write a Java 17 tool using `HexFormat` while running a Java 11 launcher. Is adding `--source 17` enough?

**No.** A JDK 11 compiler does not support Java 17. You need a JDK supporting Java 17; if Java 11 is mandatory, you must choose an API already available in Java 11.

**Scenario C.** `ApiDemo.java` uses no syntax newer than Java 11. Why does `java --source 11 ApiDemo.java` still fail?

Because beyond syntax, `--source 11` in source-file mode restricts **APIs** to Java 11. `HexFormat` does not exist in Java 11.

**Scenario D.** You need to generate `.class` files for an application running on Java 11. Should you choose `java --source 11` or `javac --release 11`?

Choose **`javac --release 11`** to produce bytecode and enforce Java 11 syntax/APIs; follow up with testing on the real runtime as needed. `java --source 11` compiles in memory and runs immediately rather than performing a packaging step.

**Scenario E.** Running `java SourceChoiceDemo.java --source 11`, the program reports two arguments. Why didn't the source level change?

Because all tokens after the source file name are passed to `main`, so `--source 11` became two program arguments. It must be placed before the file name.

## 11. Key Takeaways and Official Documentation

- `java Hello.java`: runs source code directly; defaults to the JDK executing the command.
- `java --source N Hello.java`: enforces language/API level in source-file mode, provided `N` is within the active JDK's supported range.
- `javac --release N Hello.java`: creates class files compatible with the target version, covering API, syntax, and bytecode limits.
- `java Hello`: runs a compiled class. `--source` does not select a JVM of version `N`.
- To check actual versions: inspect `java -version` and `javac -version`; to check supported levels: read `javac --help` for that JDK.

Applicable documentation for modern Java usage:
- [OpenJDK JEP 330 — Launch Single-File Source-Code Programs](https://openjdk.org/jeps/330).
- [Oracle Java launcher — Using Source-File Mode to Launch Source-Code Programs](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html).
- [Oracle `javac` command — `--source`, `--release`, and `--target`](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html).