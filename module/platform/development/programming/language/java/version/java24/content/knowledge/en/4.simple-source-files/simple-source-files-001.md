# JEP 495: Simple Source Files and Instance Main Methods (Fourth Preview in JDK 24)

## 1. Objectives and Feature Status

After this lesson, you will be able to:

- Write a concise Java program in a single `.java` file without declaring an enclosing class or `public static void main(String[] args)`.
- Understand how the JDK recognizes a *simple source file*, generates an *implicitly declared class*, and selects the `main` method to run.
- Distinguish **Java 24 preview syntax (JEP 495)** from **standardized syntax starting in Java 25 (JEP 512)**, especially for console input/output methods.
- Compile, run, and verify programs on the right JDK version; know when to transition to a regular Java class.

> **Current Status (11/2026):** JEP 495 is titled **Simple Source Files and Instance Main Methods (Fourth Preview)** in **JDK 24**. This feature is **no longer a preview feature in JDK 25 and later**: JEP 512 standardized it in JDK 25 under the name **Compact Source Files and Instance Main Methods**. Therefore, the Java 24 guide below is useful for learning the mechanics of release 24, maintaining code, or reproducing a JDK 24 environment; when writing new programs on a supported JDK, prefer the standard syntax of Java 25 or later. JDK 24 is a non-LTS release past its regular update cycle; do not choose it as a new production platform unless there is a specific requirement and maintenance policy.

Within the `JAVA_VERSION_JAVA24` module, this is a **syntax and program-launching** feature for short Java code. Its goals are independent of Stream Gatherers, Class-File API, virtual thread optimizations, AOT, or post-quantum cryptography: it can be used alongside those APIs when appropriate, but JEP 495 itself does not replace them and does not automatically make other new APIs stable.

## 2. The Problem Being Solved

Before this simplified syntax existed, an introductory Java program typically started like this:

```java
public class HelloWorld {
    public static void main(String[] args) {
        System.out.println("Xin chao, Java!");
    }
}
```

This remains a **valid and appropriate** program style for multi-class projects. However, when the goal is simply to practice variables, conditionals, loops, or write a small script, beginners have to learn several concepts early that are not yet needed for the problem: `class`, `public`, `static`, and `String[] args`.

With **JDK 24 + preview**, the `HelloWorld.java` file can be written more concisely:

```java
void main() {
    println("Xin chao, Java!");
}
```

Run with **JDK 24**:

```bash
java --enable-preview --source 24 HelloWorld.java
```

Output:

```text
Xin chao, Java!
```

In this example:

1. `main` is an **instance method** because it does not have `static`.
2. The class containing the method is **implicitly declared** by the compiler from the source file's contents.
3. `println` can be used without a prefix because a **simple source file in JDK 24** automatically imports the `static` methods of `java.io.IO`.
4. `--enable-preview` enables the experimental specification of **that exact JDK 24**.

Note: writing bare `println("...")` as shown above is **syntax specific to the JDK 24 preview**. In JDK 25+, by default you must write `IO.println("...")` or use `System.out.println("...")`. Do not copy JDK 24 examples while arbitrarily omitting `--enable-preview` or running them on a different JDK.

## 3. How Simple Source Files and Implicitly Declared Classes Work

A **simple source file** under JEP 495 is a source file containing class member declarations (methods, fields, nested classes, etc.) **not enclosed in a `class` declaration**. The compiler treats those declarations as members of an implicitly generated class, and requires the file to have a valid `main` method to launch.

Example `Profile.java`:

```java
String name = "An";

String greeting() {
    return "Xin chao, " + name;
}

void main() {
    println(greeting());
}
```

Here, `name` is a **field of the implicitly declared class**, while `greeting()` and `main()` are **instance methods**. They can reference each other just as if they were inside an explicitly declared Java class; `main` does not need to instantiate an object manually.

According to the JDK 24 specification, an implicitly declared class:

- Is a *top-level*, `final` class in the **unnamed package** that extends `Object`.
- Has a default no-argument constructor, declares no other constructors explicitly, and has no `extends` or `implements` clauses.
- Can contain fields, methods, member classes, and member interfaces. It cannot contain a `package` declaration, explicit constructors, or instance/static initializer blocks at the file level.
- Has a name chosen by the implementation environment (typically derived from the file name during compilation), but **source code cannot reference that implicit class name** to call `new Profile()`, declare a type `Profile`, or extend it.
- Must have at least one launchable `main` method; if missing, compilation fails.

Key point: **this does not discard the object-oriented model**. The class still exists; the programmer merely omits boilerplate not yet needed for a small program. As the application grows, you can wrap the existing members in an explicit class, add a package, and organize multiple classes as usual.

### Supported `main` Method Forms

Under JEP 495, the launchable method must return `void` and have one of two parameter forms: **no parameters**, or **a single `String[]` parameter** (`String...` syntax is equivalent). `main` can be `static` or an instance method; valid access levels are `public`, `protected`, or default (package-private), **never `private`**.

Examples of launchable declarations:

```java
void main() { /* ... */ }
```

```java
void main(String[] args) { /* ... */ }
```

```java
static void main() { /* ... */ }
```

```java
public static void main(String[] args) { /* ... */ }
```

The snippets above illustrate **different options**, not four methods combined in one file. You can overload `main` with the same name and different parameters; when both `main(String[])` and `main()` exist, the launcher **prefers the `String[]` form**, even if you pass no command-line arguments.

Complete example `ArgsDemo.java` on JDK 24:

```java
void main() {
    println("Khong co tham so");
}

void main(String[] args) {
    println("So doi so: " + args.length);
}
```

Run:

```bash
java --enable-preview --source 24 ArgsDemo.java mot hai
```

Output:

```text
So doi so: 2
```

For a non-`static` `main`, the launcher creates an instance of the entry class via an appropriate no-argument constructor before invoking the method. This expanded rule also applies to **explicitly declared classes** when running on a JDK that supports the feature; it is not limited to simple source files.

## 4. Two Automatic Import Mechanisms in JDK 24

### 4.1. Short Console Functions from `java.io.IO` — Use Only When Learning JEP 495

The JDK 24 preview provides `java.io.IO` and automatically imports its `static` members into a **simple source file**, equivalent to `import static java.io.IO.*;`. Useful methods include:

| Method in JDK 24 simple source file | Purpose |
|---|---|
| `println(value)` | Prints a value followed by a newline. |
| `println()` | Prints a blank line. |
| `print(value)` | Prints a value without automatically adding a newline. |
| `readln(prompt)` | Displays a prompt and reads a line of text. |
| `readln()` | Reads a line of text. |

Example `Greet.java` **specific to JDK 24**:

```java
void main() {
    String name = readln("Ten cua ban: ");
    println("Xin chao, " + name + "!");
}
```

Run `java --enable-preview --source 24 Greet.java`, then type a name in the terminal to observe the output. This console API is intended for simple interactive exercises; for business applications requiring encoding control, standard/error stream handling, logging, I/O testing, or file reading, continue using appropriate APIs such as `System.in`, `System.out`, `java.nio.file`, and a logging framework.

**Do not treat the JDK 24 preview `java.io.IO` code as a recommendation for current JDKs:** starting in JDK 25, the `IO` class moved to **`java.lang.IO`**, and its `static` methods are **no longer automatically imported**. Section 7 provides the exact migration example.

### 4.2. Automatic Import of `java.base` in Simple Source Files

In addition to `IO` methods, a simple source file in JDK 24 automatically imports public classes and interfaces from the packages exported by the `java.base` module, as if it had:

```java
import module java.base;
```

Therefore, you can directly use `List`, `Map`, `Stream`, `Collectors`, etc., without declaring `import java.util.*;` or `import java.util.stream.*;` in a **simple source file**. Example `Stats.java`:

```java
void main() {
    List<Integer> scores = List.of(7, 8, 10);
    int total = scores.stream()
        .mapToInt(Integer::intValue)
        .sum();

    println("Tong diem: " + total);
}
```

This is valid on JDK 24 with preview enabled. **Do not extrapolate** that every Java library or third-party library is automatically imported: only public types from packages exported by the `java.base` module are covered by this mechanism. APIs in other modules still need appropriate imports and module/classpath configuration. For ordinary source files with a class declaration, normal `import` rules still apply.

Starting in JDK 25, module import declarations (JEP 511) and compact source files (JEP 512) are both standard features, so **the automatic import of `java.base` types remains**; only the automatic import of console methods changed as described above.

## 5. Compiling and Running on the Exact JDK 24

Examples on Windows, macOS, or Linux all require a full **JDK 24** installation. First verify both commands belong to the right installation:

```bash
java --version
javac --version
```

Both must report a version number starting with `24`. If multiple JDKs are installed, also check the executable paths (`where.exe java` / `where.exe javac` on Windows, `command -v java` / `command -v javac` on macOS/Linux), and ensure `PATH` points to JDK 24.

### Method A: Run a Source File Directly

Save the `HelloWorld.java` example from Section 2 and run:

```bash
java --enable-preview --source 24 HelloWorld.java
```

This uses **source-file mode**: the launcher compiles the source in memory and runs it, without requiring manual compilation to `.class`. When running directly on JDK 24, the launcher documentation also allows omitting `--source 24` if `--enable-preview` is enabled; however, writing the version explicitly makes practice exercises easier to verify.

### Method B: Compile First, Then Run the Class

In the directory containing `HelloWorld.java`:

```bash
javac --enable-preview --release 24 HelloWorld.java
java --enable-preview HelloWorld
```

In common JDK 24 implementations, `javac` generates `HelloWorld.class` from the simple source file. This name is a **compiler/implementation decision**, which does not mean Java code inside is allowed to reference the implicit class by name.

You can place the output files in an `out` directory (create `out` first if needed), compile with `javac --enable-preview --release 24 -d out HelloWorld.java`, and then run `java --enable-preview -cp out HelloWorld`.

| How to run | JDK 24 | JDK 25+ using standard syntax |
|---|---|---|
| Run source file | `java --enable-preview --source 24 HelloWorld.java` | `java HelloWorld.java` |
| Compile | `javac --enable-preview --release 24 HelloWorld.java` | `javac HelloWorld.java` |
| Run compiled class | `java --enable-preview HelloWorld` | `java HelloWorld` |
| Short I/O | `println(...)`, `readln(...)` in simple source file | `IO.println(...)`, `IO.readln(...)` |

**Note on preview:** The `--enable-preview` flag must be set at **both compile time and run time** for class code using JDK 24 preview features. When using `javac --enable-preview`, `--release 24` or `--source 24` must match the version of the **compiler currently in use**. You cannot use `javac` from JDK 25+ to compile JDK 24 preview syntax merely by adding `--release 24 --enable-preview`; use JDK 24 itself or update the code to the standardized syntax.

Build outputs that use preview features should not be treated as binary artifacts compatible long-term with future JDKs. When upgrading the JDK or standardizing a project, **recompile from source**, run tests, and check for API changes.

## 6. Practice: Summing Numbers from Command-Line Arguments

Problem: write a program that accepts one or more integers, computes their sum, and prints the result. The `Sum.java` example below uses **Java 24's JEP 495**:

```java
void main(String[] args) {
    if (args.length == 0) {
        println("Cach dung: java ... Sum.java <so1> <so2> ...");
        return;
    }

    int total = 0;
    for (String value : args) {
        total += Integer.parseInt(value);
    }

    println("Tong = " + total);
}
```

Run:

```bash
java --enable-preview --source 24 Sum.java 3 5 7
```

Output:

```text
Tong = 15
```

The example shows that `void main(String[] args)` both avoids unnecessary declarations and reads command-line arguments. However, `Integer.parseInt` throws `NumberFormatException` if an argument is not an integer, and `int` addition can overflow when the sum exceeds the range. For serious applications, add input error handling and choose an appropriate numeric type.

**Self-check exercises:**

1. Change `main(String[] args)` to `main()` and try referencing `args`; explain the compilation error.
2. Add a method `int parse(String value)` in the same file and call it from `main`; observe that both methods are members of the same implicit class.
3. Add an overloaded `void main()` alongside `void main(String[] args)` and verify which method is selected.
4. Port `Sum.java` to JDK 25+ by changing `println` to `IO.println` and removing the preview flags; rerun with the same inputs.

## 7. Migrating from JEP 495 to Current JDKs: JEP 512 (Java 25+)

This is the most important section for avoiding keeping **outdated** preview examples.

| Aspect | JDK 24 — JEP 495 (Fourth Preview) | JDK 25+ — JEP 512 (Standard) |
|---|---|---|
| Feature name | *Simple Source Files and Instance Main Methods* | *Compact Source Files and Instance Main Methods* |
| Status | Preview; requires `--enable-preview` | Standard language feature; **no preview flag needed for this feature** |
| `void main()` outside a class | Supported with preview enabled | Supported by default |
| Instance `main` in an explicit class | Supported with preview enabled | Supported by default |
| Automatic import from `java.base` in compact file | Yes | Yes |
| Console utility class | `java.io.IO` (preview API) | `java.lang.IO` (standard) |
| Short console call in file | `println("Hi")` | `IO.println("Hi")` |
| Direct execution | `java --enable-preview --source 24 Hi.java` | `java Hi.java` |

**Example code suitable for JDK 25+ (`HelloWorld.java`):**

```java
void main() {
    IO.println("Xin chao, Java!");
}
```

Run:

```bash
java HelloWorld.java
```

**If you want the same I/O expression across JDK 24 and JDK 25+:**

```java
void main() {
    System.out.println("Xin chao, Java!");
}
```

This code avoids depending on the relocated `IO` class and `static` import behavior. However, **`--enable-preview` is still needed on JDK 24**, because using `void main()` without an enclosing `class` is itself a preview feature in that release. If you need to support even older Java versions, use an explicit class with `public static void main(String[] args)`.

### How to Upgrade Legacy Java 24 Code

1. Switch the compilation and runtime JDK to a supported version with JEP 512 (JDK 25+), confirming `java --version` and `javac --version`.
2. In simple source files, change unprefixed `println(...)`, `print(...)`, and `readln(...)` calls to `IO.println(...)`, `IO.print(...)`, and `IO.readln(...)`, or replace them with appropriate standard I/O APIs.
3. If the code explicitly references `java.io.IO`, change it to `java.lang.IO`; check import locations and console behavior (the `IO` implementation also changed in JDK 25).
4. Remove `--enable-preview` when **no other preview features are used** in the project.
5. Recompile and rerun tests; review build environments, IDEs, scripts, and CI pipelines because they may configure JDK/preview flags separately.

Example of **incompatibility across versions**: copying bare `println("Hi")` verbatim from a JDK 24 lesson into a compact source file on JDK 25 and running `java Hi.java` can fail with a method-not-found error. Change it to `IO.println("Hi")` or `System.out.println("Hi")`.

## 8. When Should You Use It?

**Good fit:** Java exercises, algorithm demonstrations, API exploration scripts, very small command-line tools, Java 24/25 training examples, or manual test files with a single clear entry point.

**Move to explicit classes and full project structure** when code needs named packages, shared APIs across multiple classes/modules, DI/frameworks, structured automated testing, dependency management, and team-scale build configuration. Simple/compact source files only reduce initial boilerplate; they are **not** a new Java language, do not replace Maven/Gradle, and do not solve project architecture management.

For codebases supporting multiple JDK releases, consider:

- Using `class` + `public static void main(String[] args)` for broad compatibility.
- Using compact source files following the JDK 25+ standard when the project baseline is 25 or higher.
- Using JDK 24 preview only to verify code or behavior tied to that version; avoid introducing JDK 24 preview dependencies into new production code.

## 9. Common Errors and Verification

| Symptom | Resolution |
|---|---|
| On JDK 24: "preview features are disabled" error | Add `--enable-preview` when running source files; when compiling manually use `javac --enable-preview --release 24`, and when running the class add `java --enable-preview`. |
| On JDK 24: `IO.println` not found like in JDK 25 examples | Use the auto-imported `println` in a simple source file, or `System.out.println`. JDK 25's `java.lang.IO` does not exist at the same location on JDK 24. |
| On JDK 25+: `println` not found | Change to `IO.println` (or `System.out.println`); do not confuse preview syntax with standard syntax. |
| `javac --enable-preview --release 24` reports an error on JDK 25 | You can only enable preview features for the exact JDK version doing the compilation; use JDK 24 or upgrade the source to JEP 512. |
| Have `void main()` but `args` does not exist | Use `void main(String[] args)` if you need command-line arguments. |
| File has multiple `main` methods and runs the wrong branch | Remember `main(String[])` takes priority over `main()`; avoid confusing overloads. |
| Trying to `new` the implicit class from other Java code | The implicit class has no name you can reference in source; convert it to an explicitly declared class if you want to reuse it. |
| IDE runs it, terminal does not (or vice versa) | Verify the actual JDK used by the IDE, terminal, build tool, and preview flags; check `java --version` and `javac --version`. |

## 10. Knowledge Checklist

- [ ] Can explain why `void main()` outside a `class` still has a real Java class behind it.
- [ ] Can distinguish `main()`, `main(String[] args)`, instance vs. `static`, and know the precedence rule when both parameter forms exist.
- [ ] Successfully ran at least one simple source file using **JDK 24 + `--enable-preview`** if practicing on version 24.
- [ ] Know that `java.io.IO` and unprefixed `println(...)` calls belong to **JDK 24 preview**.
- [ ] Know that **JDK 25+** syntax is `IO.println(...)` with `java.lang.IO` and **requires no preview flag** for compact source files.
- [ ] Know when an explicit class is required and when to upgrade off JDK 24.

## Official References

1. [OpenJDK — JEP 495: Simple Source Files and Instance Main Methods (Fourth Preview)](https://openjdk.org/jeps/495) — scope and design of the feature in JDK 24.
2. [Oracle — Java 24: Simple Source Files and Instance Main Methods](https://docs.oracle.com/en/java/javase/24/language/simple-source-files-and-instance-main-methods.html) — examples and implementation rules in JDK 24.
3. [Oracle — Java 24: Preview Features](https://docs.oracle.com/en/java/javase/24/language/preview-language-and-vm-features.html) — how to use `--enable-preview` at compile time and run time.
4. [Oracle — Java 24: `java` Launcher](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html) — direct source-file execution mode.
5. [OpenJDK — JEP 512: Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512) — standardized specification in Java 25.
6. [Oracle — Java 25: Compact Source Files and Instance Main Methods](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html) — `IO.println` syntax and standard execution.
7. [Oracle — Java Language Changes for Java SE 25](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html) — differences between JEP 495 and JEP 512.
