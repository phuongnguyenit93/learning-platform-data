# Converting a Small Program into an Explicit Class with a Package

## 1. Why Convert from a Simple/Compact Source File?

Java supports writing very short programs without declaring an explicit class. For example, a source file can directly contain a `void main()` method, data fields, and helper methods. The compiler generates an **implicitly declared class** for all of that content. This style is well suited for learning Java, algorithm demonstrations, prototyping tools, or writing small utilities.

When a program grows to multiple files, needs to be called from other applications, needs a public API, automated test organization, or packaging into a JAR/service, we usually want to convert it into an **explicitly named class inside a named package**. This is a structural change to the source code; business calculations and outputs should remain unchanged.

**Version milestones must be distinguished:**

| JDK Milestone | Feature Name | Status and Usage |
| --- | --- | --- |
| **Java 24** | *Simple Source Files and Instance Main Methods*, [JEP 495](https://openjdk.org/jeps/495) | **Fourth preview**. Files using implicit-class syntax require `--enable-preview` when compiling/running on JDK 24. |
| **Java 25 LTS** | *Compact Source Files and Instance Main Methods*, [JEP 512](https://openjdk.org/jeps/512) | **Finalized**, no `--enable-preview` needed. This is the appropriate name and status when describing small programs on current JDKs. |
| **Java 26–27** | *Compact Source Files and Instance Main Methods* | Remains standard syntax and works normally. Examples using finalized JDK 25 features apply to newer JDKs. |

**Update milestone: 29/11/2026.** This lesson sits in module `JAVA_VERSION_JAVA24`, but prioritizes conversion results usable on **JDK 25 LTS or JDK 27**, rather than forcing new applications to depend on Java 24's historical preview. If only standard `main` and pre-existing APIs are needed, the converted class can even be compiled with `--release 21` to run on JDK 21 LTS.

### Learning Objectives

After this lesson, you will:

1. Understand why an implicitly declared class cannot be placed directly into a named package merely by adding a `package` line.
2. Move fields, helper methods, and `main` into an explicit class while preserving identical behavior.
3. Add `import` statements previously provided automatically by compact files, and handle `IO` differences between JDK 24 and JDK 25.
4. Organize directories by package, compile, run, package as a JAR, and verify the program after refactoring.
5. Choose when to keep a compact source file and when to use an explicit class/package.

## 2. Recognizing the Limitations of an Implicitly Declared Class

A compact source file can be written like this on **JDK 25+**:

```java
// QuickTasks.java — compact source file, JDK 25+
List<String> tasks = List.of("Phân tích", "Kiểm thử", "Bàn giao");

void printTasks() {
    for (String task : tasks) {
        System.out.println("- " + task);
    }
}

void main(String[] args) {
    String title = args.length == 0 ? "Sprint" : args[0];
    System.out.println("Công việc " + title + " - " + LocalDate.now());
    printTasks();
}
```

Save the code above as `QuickTasks.java`, then run on **JDK 25 or later**:

```bash
java QuickTasks.java "Kế hoạch A"
```

The example uses `List` (`java.util`) and `LocalDate` (`java.time`) **without `import` statements**. This is valid in a compact source file because public top-level types in packages exported by `java.base` are imported automatically, equivalent to `import module java.base;`. An implicitly declared class is also generated automatically, and `void main(String[] args)` is an instance method invoked by the launcher after instantiating an object.

On **JDK 24 itself**, this syntax is preview. To reproduce the example on JDK 24:

```bash
java --enable-preview --source 24 QuickTasks.java "Kế hoạch A"
```

This command is for **reproducing JDK 24 behavior**. On JDK 25+, `--enable-preview` is not needed for compact source files.

Characteristics of the implicitly declared class to keep in mind:

- It is a `final` top-level class in the **unnamed package**, with no name that other Java source code can reference directly as a normal API class.
- Fields/methods outside an explicit class still become **members** of the implicit class; fields and methods without `static` are instance members.
- It has an implicitly generated no-argument constructor, but does not allow explicit constructors or `extends`/`implements` clauses on the implicit class itself.
- It must have a launchable `main` method; in multi-component applications, clear class names and package paths are needed for smooth integration.

**You cannot turn a compact source file into a file in a named package simply by adding `package com.example;` at the top**: by specification, an implicitly declared class belongs to the unnamed package. You must first **wrap the members in an explicit `class` declaration**, and then add the package.

## 3. Refactoring Workflow: From Small File to Explicit Class

Suppose we want to convert `QuickTasks.java` above into the class `com.example.tasks.TaskApp`. Proceed step by step:

1. **Name the responsibility:** choose `TaskApp` as the class name and `com.example.tasks` as the namespace. This is a project decision, not a JDK-mandated name.
2. **Move members into the class:** keep the `tasks` field and `printTasks()` method as instance members. Do not automatically turn every field into `static`, as that changes state management.
3. **Create an explicit entry point:** use `public static void main(String[] args)` calling `new TaskApp().run(args)`; move the old logic from instance `main` into `run`. This uses long-standing stable Java syntax, without relying on JDK 25's instance-main feature.
4. **Add imports:** `List` and `LocalDate` must be explicitly imported in an ordinary source file if you want to use simple names without `import module java.base;`.
5. **Add the `package` line at the top** and place the file in the directory matching the package name.
6. **Compile and run by fully qualified name**, verify output and command-line arguments; only then update build commands, tests, CI, and documentation.

### 3.1. Code After Conversion

Create the file `src/main/java/com/example/tasks/TaskApp.java`:

```java
package com.example.tasks;

import java.time.LocalDate;
import java.util.List;

public final class TaskApp {
    private final List<String> tasks =
            List.of("Phân tích", "Kiểm thử", "Bàn giao");

    public static void main(String[] args) {
        new TaskApp().run(args);
    }

    private void run(String[] args) {
        String title = args.length == 0 ? "Sprint" : args[0];
        System.out.println("Công việc " + title + " - " + LocalDate.now());
        printTasks();
    }

    private void printTasks() {
        for (String task : tasks) {
            System.out.println("- " + task);
        }
    }
}
```

Points to observe:

- `TaskApp` has a **valid Java name** inside package `com.example.tasks`, so other classes can reference it once the class is on the classpath/module graph with permitted access.
- `public final class TaskApp` preserves the `final` nature of the implicit class if you wish to keep that design intent; `final` is **not required** for explicit classes.
- The standard `main` method is `static`; it creates a `TaskApp` object. Fields and helpers remain instance members as before.
- Business logic moves into `run(args)` without altering conditions or computations. Object instantiation occurs before calling `run`, analogous to the launcher creating an instance for the implicit class's instance `main`.
- `private` is simply a reasonable encapsulation choice in this example. If a method needs to be called by another class, design the access level appropriately; do not mechanically make everything `private`.

### 3.2. Before and After Diagram

```mermaid
flowchart LR
    A["QuickTasks.java<br/>compact source file<br/>unnamed package"] --> B["Wrap in class and declare package"]
    B --> C["com.example.tasks.TaskApp<br/>ordinary source file"]
    C --> D["public static main(args)"]
    D --> E["new TaskApp().run(args)"]
    E --> F["tasks field + printTasks()"]
```

### 3.3. Separating Structural Conversion from Logic Changes

| Component in compact file | In explicit class | Why |
| --- | --- | --- |
| Field `List<String> tasks` | `private final List<String> tasks` | Preserves per-instance state; `final` fits since the reference is never reassigned in the example. |
| Method `void printTasks()` | `private void printTasks()` | Still invoked on the same object. |
| Instance `void main(String[] args)` | `public static void main(String[] args)` + instance `run(args)` | Provides a traditional launcher entry point compatible across long-term supported JDKs. |
| `List`, `LocalDate` auto-imported | `import java.util.List;`, `import java.time.LocalDate;` | Ordinary source files lack the implicit module import of compact source files. |
| Unnamed package | `package com.example.tasks;` | Gives the class a stable identity and allows use from other named packages per access rules. |
| `java QuickTasks.java ...` | `java -cp build/classes com.example.tasks.TaskApp ...` | Runs the compiled class via fully qualified name and classpath root. |

## 4. Directory Layout, Compiling, and Running with the Proper Package

Minimal structure:

```text
task-app/
└── src/
    └── main/
        └── java/
            └── com/
                └── example/
                    └── tasks/
                        └── TaskApp.java
```

The `src/main/java` directory is a common Maven/Gradle Java source convention; a pure `javac` project is not strictly required to name it `src/main/java`. **What matters** is keeping package directories and the classpath root consistent.

From the `task-app` root directory, run:

```bash
# Compile the class into .class files under build/classes.
javac -d build/classes src/main/java/com/example/tasks/TaskApp.java

# Run using the package-qualified class name, without the .java extension.
java -cp build/classes com.example.tasks.TaskApp "Kế hoạch A"
```

Output looks like (date depends on when you run it):

```text
Công việc Kế hoạch A - 2026-11-29
- Phân tích
- Kiểm thử
- Bàn giao
```

Data invariants to preserve: the same title, exact three task lines, same order, and same system date during the same run. This is simple evidence that adding a package did not alter behavior. On another day, `LocalDate.now()` naturally reflects the current date.

**When targeting JDK 21 LTS** and the source uses only Java 21-compatible APIs:

```bash
# Compile with JDK 25/27 while generating bytecode/API targeting Java 21.
javac --release 21 -d build/classes src/main/java/com/example/tasks/TaskApp.java
java -cp build/classes com.example.tasks.TaskApp "Kế hoạch A"
```

The second command requires a **JDK 21 or later** runtime. This example uses `List.of`, `LocalDate`, a for-each loop, and classic `main`, so target 21 works. If a program uses APIs introduced in JDK 24 such as **Stream Gatherers** or the **Class-File API**, set the baseline accordingly; adding a package does not make JDK 24 APIs run on JDK 21.

`--enable-preview` is not needed to compile/run **the converted class above**, even on JDK 24, because it uses an ordinary class and classic `main`. Preview flags are only needed if other parts of the code actually use preview features of the active JDK.

### 4.1. Packaging as an Executable JAR

After compilation, you can create a JAR with the fully qualified main class:

```bash
jar --create --file build/task-app.jar \
    --main-class com.example.tasks.TaskApp \
    -C build/classes .

java -jar build/task-app.jar "Kế hoạch A"
```

The `\` in the illustrative command is for line continuation in POSIX shells; on **PowerShell/Windows**, write the `jar` command on **one line** or use your shell's line-continuation syntax. `java -jar` reads `Main-Class` from the manifest generated by `jar --main-class`.

For complex applications, the JAR must include or declare all dependencies. This example uses only `java.base`, so no external libraries are needed.

## 5. When Can You Keep `void main()` in an Explicit Class?

Starting in **JDK 25**, **instance main methods are also final**. Thus, if a project runs solely on JDK 25+ and wants to stay close to the original small program structure, you can wrap it in a class and keep `void main`:

```java
package com.example.demo;

public final class GreetingApp {
    void main() {
        System.out.println("Xin chào!");
    }
}
```

Compile/run on JDK 25+:

```bash
javac -d build/classes src/main/java/com/example/demo/GreetingApp.java
java -cp build/classes com.example.demo.GreetingApp
```

This is **valid, current practice** on JDK 25+, not an outdated trick. However, **if you need to run on JDK 21 or avoid depending on the new launcher protocol**, choose `public static void main(String[] args)`. On **JDK 24**, instance `main` is still preview, even when wrapped in a packaged class; moving into a class does not turn instance `main` into a final feature in JDK 24.

When code has many instance fields, you can use a classic static `main` solely as the entry point while keeping business logic in instance methods (`run`, `execute`, `start`, etc.). That avoids turning numerous fields into `static`.

## 6. Compatibility Pitfalls Between JDK 24 Preview and JDK 25 Final

One notable change that **should not be carried over verbatim from old Java 24 guides to current JDKs** is the console I/O API.

In JDK 24, simple source files had an implicit static import of **`java.io.IO`** (preview) methods, allowing:

```java
// Illustrating preview syntax on JDK 24 only.
void main() {
    println("Xin chào!");
}
```

From JDK 25 onward, the feature is final, but:

- The basic I/O helper class moved to **`java.lang.IO`** (no longer `java.io.IO`).
- Methods `IO.println`, `IO.print`, and `IO.readln` are **no longer implicitly static-imported** in compact source files.
- Therefore, on JDK 25+, explicitly write `IO.println("Xin chào!");` or `System.out.println("Xin chào!");` rather than relying on unqualified `println(...)`.
- When converting to an **ordinary source file with a package**, still review every name that was implicitly imported in the compact file, including classes from `java.util`, `java.time`, `java.io`, and `java.nio.file`.

Equivalent example for JDK 25+:

```java
// Current compact source file on JDK 25+.
void main() {
    IO.println("Xin chào!");
}
```

When converting to an explicit class and wanting Java 21+ compatibility, choose `System.out.println` as in the main example; it does not rely on the new `IO` class. If you need interactive input like `IO.readln` with a Java 21 baseline, write input handling using APIs available in the target version (such as `BufferedReader` or `Scanner`) and retest input/EOF handling. Do not mechanically swap package names without verifying behavior.

### Why Must Imports Be Re-added?

In a compact file, the compiler automatically applies the effect of `import module java.base;`. Once converted to an ordinary class, **only `java.lang.*` remains implicitly imported as in standard Java**. To use `List` and `LocalDate` by their simple names, you must:

- add `import java.util.List;` and `import java.time.LocalDate;` (recommended for explicit dependencies and targeting JDK 21); or
- write fully qualified names, such as `java.util.List`; or
- if the project requires JDK 25+, consider `import module java.base;` (finalized in JDK 25 via JEP 511), though unnecessary for this example.

**Do not use `--enable-preview` as a blanket workaround for missing `import` errors**. Missing type names in an ordinary class are a name-resolution or module/classpath issue, separate from enabling preview features.

## 7. Moving Multiple Files into Packages and Scaling the Code

A compact file is a good choice for a standalone program. Once multiple responsibilities emerge, packages let you organize code into named classes and APIs.

Example organization:

```text
src/main/java/
└── com/example/tasks/
    ├── TaskApp.java
    ├── TaskService.java
    └── TaskReport.java
```

An independent business-logic class:

```java
package com.example.tasks;

import java.util.List;

public final class TaskReport {
    public long countTasks(List<String> tasks) {
        return tasks.size();
    }
}
```

`TaskApp` can instantiate `TaskReport` to use this capability; other modules can also use it given proper classpath/module path and access permissions. That is the benefit of **public class names, packages, and clear API contracts**. If you want module-level access control (JPMS), you can add `module-info.java` with `exports`/`requires` per project architecture; **having a named package does not automatically make the app a named module**, and this conversion does not require JPMS.

When moving files into packages:

- Keep the file name matching the **public top-level class**, e.g., `TaskApp.java` containing `public class TaskApp`.
- Place `package` before `import` statements, and `import` statements before the class declaration.
- Use `public` for classes that genuinely belong to the public API; use package-private or `private` for internal details with appropriate scope.
- Update resource lookup paths carefully: `Class.getResourceAsStream("config.txt")` searches relative to the **current class's package**, so results can change after adding a package. For fixed resources, consider classpath-absolute paths like `/com/example/tasks/config.txt` and add tests.
- `Path.of("data.csv")` resolves relative to the **process working directory**, not automatically relative to the package. If launch commands or working directories change, verify data files are still found properly.
- Update every script, IDE run configuration, service entry point, and test referencing the old class name or assuming the unnamed package.

## 8. Verifying Correctness After Conversion

A small yet meaningful verification plan:

| Check | Before conversion | After conversion | Expectation |
| --- | --- | --- | --- |
| No arguments | `java QuickTasks.java` on JDK 25+ | `java -cp build/classes com.example.tasks.TaskApp` | Default title is `Sprint`. |
| One argument | `java QuickTasks.java "Kế hoạch A"` | `java -cp build/classes com.example.tasks.TaskApp "Kế hoạch A"` | Title is preserved, including spaces when quoted. |
| List data | Items `Phân tích`, `Kiểm thử`, `Bàn giao` | Same values, same order | Output includes all three lines; no duplicates or missing items. |
| Current date | `LocalDate.now()` | `LocalDate.now()` | Same date within the same timezone/run context; do not hardcode dates in long-term tests. |
| Version compatibility | JDK 24 needs preview, JDK 25+ is final | `public static main` needs no preview | Builds and runs without preview flags if no other preview features are used. |
| Project integration | Implicit class cannot be called by name from other sources | `com.example.tasks.TaskApp` and related classes exist | Other code accesses public API when classpath/modules are configured properly. |

If the project needs automated testing, separate computational logic from `main` and I/O, then cover the appropriate classes/methods with unit tests. Time-dependent tests should inject a `Clock` (as logic grows) for deterministic comparisons rather than relying on `LocalDate.now()` in tests.

### Common Errors

| Error / Symptom | Common Cause | Fix |
| --- | --- | --- |
| `class, interface, enum, or record expected` | Left `void main` or fields outside the class in an ordinary source file. | Move all members inside the explicit class's braces. |
| `cannot find symbol: class List` / `LocalDate` | Still relying on auto-imports exclusive to compact source files. | Add `import java.util.List;` and `import java.time.LocalDate;`. |
| `non-static method ... cannot be referenced from a static context` | `public static main` calls an instance method directly. | Instantiate `new TaskApp().run(args)` or redesign if `static` is truly intended. |
| `class TaskApp is public, should be declared in a file named TaskApp.java` | Did not rename the file to match the public class. | Rename it to `TaskApp.java`. |
| `Could not find or load main class TaskApp` | Ran with the short name after adding a package, or set the wrong classpath root. | Use `-cp build/classes com.example.tasks.TaskApp`. |
| `NoClassDefFoundError` or class-not-found error when running JAR | Missing dependencies or incorrect packaging, not caused by the `package` statement itself. | Check classpath, JAR layout, manifest, and libraries. |
| `UnsupportedClassVersionError` | Compiled with a higher release than the deployment runtime. | Choose an appropriate `--release` and verify APIs used. |
| `cannot find symbol: method println(...)` after upgrading JDK | Legacy code relied on implicit static import from JDK 24 preview `java.io.IO`. | Use `IO.println` on JDK 25+ or `System.out.println` for broad compatibility. |
| Runs, but fails to find configuration file | Package-relative resource lookup or working directory changed. | Check `getResourceAsStream`, `Path.of`, and resource packaging. |

## 9. When to Keep a Compact Source File vs. When to Convert

| Keep compact source file (JDK 25+) | Convert to ordinary class with package |
| --- | --- |
| Exercises, learning examples, single-file scripts, apps needing no external API. | Multi-file projects needing namespaces, public APIs, separation of concerns, CI/tests, build pipelines. |
| Want minimal boilerplate; standalone program with no need to reuse the implicit class elsewhere. | Need a named class to reference, fixed launcher configuration, JAR/service packaging, or framework integration. |
| Can target Java 25+ where the feature is final, or intentionally teaching Java 24 preview. | Need a broader baseline like Java 21, or want to avoid depending on instance-main syntax. |

There is no rule requiring you to **always** convert every compact source file into a verbose class. Compact source files are a standard feature from JDK 25 onward and remain appropriate for small programs. Conversion pays off when **organization, reuse, testing, distribution, or compatibility** needs warrant it.

### Practice Exercises

1. Convert a `void main()` program that just prints a greeting into `public class GreetingApp` inside `package com.example.demo;` and run it by fully qualified name.
2. Add a task-count field and an instance method `countTasks()`; refactor without turning the field into `static`.
3. Use `List`, `Map`, and `LocalDate` in a JDK 25 compact source file, then wrap it into an ordinary class and add the required imports.
4. If you have a JDK 24 example using unqualified `println(...)`, convert it to `System.out.println(...)`, then try compiling the explicit version for Java 21.
5. Package a JAR with `--main-class com.example.tasks.TaskApp`, run it with two different argument values, and compare the output with the original compact version.

## 10. Current Reference Sources

- [OpenJDK JEP 495 — Simple Source Files and Instance Main Methods (Fourth Preview)](https://openjdk.org/jeps/495): status, syntax, and scope **specific to JDK 24**.
- [Oracle Java 24 — Simple Source Files and Instance Main Methods](https://docs.oracle.com/en/java/javase/24/language/simple-source-files-and-instance-main-methods.html): preview specification and auto-import mechanics in JDK 24.
- [OpenJDK JEP 512 — Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512): feature **finalized in JDK 25** and its goals for small programs.
- [Oracle Java 25 — Compact Source Files and Instance Main Methods](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html): official guide to implicit classes, instance main, module imports, and scaling programs into ordinary classes.
- [Oracle Java 25 — Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): confirms moving `IO` to `java.lang.IO` and removing implicit static imports.
- [Oracle Java 27 — Language Changes Summary](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-summary.html): cross-reference for the final status of Compact Source Files in newer JDKs.
- [Oracle Java 25 — The `javac` Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html) and [The `java` Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `--release`, `-d`, classpath, and launching options.

**Remember:** **Converting a small program into an explicit class with a package** consists of wrapping members in `class`, declaring `package`, restoring imports, choosing an appropriate `main`, and updating compile/run paths. When broad compatibility and easy integration matter, `public static void main(String[] args)` delegating to instance logic is a solid choice. Meanwhile, compact source files are a **standard feature since JDK 25**, so you can keep them whenever a single small file is genuinely all the application needs.
