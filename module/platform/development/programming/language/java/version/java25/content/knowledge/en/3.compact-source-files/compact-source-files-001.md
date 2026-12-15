# Purpose and Official Status of Compact Source Files in Java 25

## 1. What problem do compact source files solve?

**Compact source files** are a way to write a small Java program in a `.java` file without starting with a `class` declaration. Instead of requiring learners to immediately understand `public`, `static`, `String[] args`, classes, and packages, Java lets them focus on foundational constructs such as variables, expressions, methods, conditionals, and loops.

For example, a Java 25 program can consist of just:

```java
// Hello.java — Java 25
void main() {
    IO.println("Hello, Java 25!");
}
```

Run it immediately with JDK 25:

```bash
java Hello.java
```

Output:

```text
Hello, Java 25!
```

This is still **Java**, not a separate scripting language or a mode that bypasses type rules. The compiler generates an **implicitly declared class** to hold the `main` method. The program is still compiled into bytecode and executed on the JVM.

In the **JAVA_VERSION_JAVA25** learning module, the goal is to recognize the Java 25 features that have practical value when writing small programs, experimenting with APIs, and evaluating JDK upgrades. In particular, this lesson uses only **syntax and rules that are official in Java 25**, avoiding idioms from earlier preview releases.

### 1.1. Why did Java need a shorter source form?

In earlier versions, a "Hello World" lesson typically started with:

```java
public class Hello {
    public static void main(String[] args) {
        System.out.println("Hello!");
    }
}
```

This structure is still **valid and appropriate** when writing large programs. However, for a beginner or a few-line experiment, it introduces many concepts not directly related to the task at hand:

| Traditional component | Meaning in large applications | Why it can be deferred in small programs |
| --- | --- | --- |
| `class Hello` | Defines a type and a namespace for members | No need to build an API or class hierarchy yet |
| `public` | Access rule for the class/method | No need to publish an API yet |
| `static` | Class member rather than object member | No need to learn the object model before loops and functions |
| `String[] args` | Receives command-line arguments | Not needed when not reading arguments |
| `package`/`module-info.java` | Naming organization, reusability, and packaging | Not needed for a standalone program |

Compact source files make it possible to **start simple and gradually add structure as the need arises**. This is the main purpose of the feature: improving the *programming in the small* experience, not replacing classes, packages, or the Java Platform Module System (JPMS) for large systems.

### 1.2. Scenarios worth using

- Introductory practice exercises on variables, expressions, conditionals, functions, and loops.
- Code to test a JDK 25 API, such as `List`, `Map`, `LocalDate`, `Files`, or `Stream`.
- A standalone utility to process test data, output a short report, or validate a technical hypothesis.
- Examples in documentation, workshops, or demonstrations that do not need a full Maven/Gradle project layout.

There is **no default benefit** in mass-converting a Spring Boot codebase, a public library, or a multi-package application to compact source files. Those systems need clear APIs, namespaces, and standard build/test structures.

## 2. Official status in Java 25

The feature is standardized by **JEP 512 — Compact Source Files and Instance Main Methods** and **became an official (permanent/final) feature in Java 25**. This is the most important point when assessing whether code still applies today.

| Item | Status with JDK 25 |
| --- | --- |
| Compact source files | **Official**, part of Java language syntax |
| Implicitly declared class | **Official**, inferred by the compiler from a compact source file |
| Instance `void main()` | **Official**, a `main` method that can be invoked by the launcher |
| Instance `void main(String[] args)` | **Official** |
| Auto-import of public types in packages exported by `java.base` | **Official** for compact source files |
| `java.lang.IO` for simple console I/O | **Available in Java 25** |
| `--enable-preview` just to run JEP 512 examples | **Not required** with `--release`/JDK 25 |
| Using `java.io.IO` forms and automatic `println(...)` calls from old previews | **Not recommended syntax/behavior in Java 25** |

This feature went through several preview iterations, but Java 25 hands-on lessons rely solely on its **finalized form**. One notable change: in Java 25, the console utility class is `java.lang.IO`; its static methods **are not automatically static-imported** into compact source files. Therefore, new examples write `IO.println(...)` or explicitly `import static java.lang.IO.println;`.

### 2.1. JEP 512 includes two related but distinct capabilities

1. **Compact source file:** allows declaring methods/fields outside an explicit `class` declaration. The compiler wraps them in an implicit class.
2. **Instance `main` method:** allows using a non-`static` `main` that does not require `public` and may omit the `String[]` parameter. The launcher rules for `main` are also useful for explicitly declared classes when Java 25 conditions are met.

Do not assume that **every file with `void main()` is a compact source file**. The following example has an explicit class, so it remains ordinary Java source:

```java
// ExplicitApp.java — not a compact source file
class ExplicitApp {
    void main() {
        IO.println("This is an explicitly declared class.");
    }
}
```

Conversely, in the `Hello.java` example at the beginning of the lesson, `main` sits directly at the source-file level and thus forms a compact compilation unit.

### 2.2. Java 25 does not require preview flags for JEP 512

With JDK 25 properly selected as verified by `java -version`, the examples above run directly:

```bash
java --version
java Hello.java
```

You can also compile explicitly with `javac`:

```bash
javac Hello.java
java Hello
```

In this simple example, `javac` can generate `Hello.class` and `java Hello` can run it. The class name in bytecode is chosen from the filename by the implementation tool; **it is not a type name that source code is allowed to reference directly**. For learning purposes or single-file utilities, using `java Hello.java` is a clear approach that depends less on details of the implicit class.

**Distinguish the two mechanisms:** the ability to run a `.java` file directly via the launcher is *source-file mode*; JEP 512 adds the compact source file form and instance `main` options. A program with an explicit class can also be run from source, and a compact source file can also be pre-compiled. These are complementary capabilities.

## 3. Nature of a compact source file

When encountering a method declared directly at the source-file level, `javac` interprets the methods, fields, and member type declarations in that file as **members of an implicitly declared class**.

An example with an additional method:

```java
// Greeting.java
String greeting(String name) {
    return "Hello, " + name + "!";
}

void main() {
    IO.println(greeting("An"));
    IO.println(greeting("Binh"));
}
```

Conceptually, you can imagine a class containing these two instance methods. This is only a mental model for explanation; **the programmer does not write that class declaration**.

### 3.1. Characteristics of the implicit class

According to the Java 25 specification, the implicit class generated from a compact source file has the following characteristics:

- It is a **`final` top-level class**, belonging to the **unnamed package** and residing in the **unnamed module**.
- It extends `java.lang.Object` directly; **it implements no interfaces** on the implicit class declaration.
- It has an implicitly declared **no-argument default constructor**; you cannot declare a custom constructor for it.
- It contains the fields, methods, and member class/interface declarations written at the file level.
- It must have at least one `main` that satisfies Java's launch rules; this condition is checked at compile time.
- It has a name determined by the compilation environment, but **that name cannot be used in source code** to instantiate objects or declare another type referencing it.

This class is not "invisible" at runtime: the JVM still executes the bytecode of a class. Only the class declaration and naming are omitted from the source program.

### 3.2. What can be placed at the file level?

Valid member declarations, for example:

```java
// CounterDemo.java
int start = 10;                    // Instance field

int nextValue() {                  // Instance method
    return start + 1;
}

record Pair(int left, int right) { // Member type
    int sum() {
        return left + right;
    }
}

void main() {
    var pair = new Pair(start, nextValue());
    IO.println(pair.sum());        // 21
}
```

This style still enforces Java's type, scope, access, and initialization rules. `record Pair` is a **named member type**, explicitly declared inside the implicit class. Meanwhile, the enclosing class still has no name usable in source code.

A compact source file is **not** a form of "free-standing statements at the file level." The following example is invalid:

```java
// Invalid: executable statement directly at file level
IO.println("Wrong place");
int x = 1;
void main() { }
```

To execute a statement, place it inside `main` or an appropriate method/initializer block of an ordinary class. In a compact source file, file-level member declarations do not allow inserting an `if`/`for`/function call as a top-level statement.

### 3.3. Intentional limitations

| Limitation | Practical consequence |
| --- | --- |
| No `package` declaration for a compact source file | The program is in the unnamed package; inconvenient when packaging multi-package libraries/applications |
| Cannot reference the implicit class by name in Java source | Cannot use it as an API type, `new Hello()`, or extend from it |
| Cannot declare a constructor or initializer for the enclosing class at file level | When custom lifecycle/subclassing is needed, declare an explicit class |
| Does not automatically become a named Java `module` | No `exports`/`requires` mechanism of a named module just from a compact file |
| Must have a launchable `main` method | This file is meant to represent a standalone program or entry point |
| Does not fully replace codebase class/package organization | Should transition to ordinary class structure as complexity grows |

If a project relies on Spring Boot component scanning, package conventions, public APIs, reflection, or build/test tools that assume named classes, consider using explicit classes. Do not prioritize saving a few lines over system maintainability and clarity.

## 4. `main` rules in Java 25

### 4.1. `main` is no longer required to have the traditional form

For small programs, the following declarations can serve as valid entry points when they meet the launcher's requirements:

```java
// Option A: program does not need command-line arguments
void main() {
    IO.println("Running without arguments.");
}
```

```java
// Option B: program needs command-line arguments
void main(String[] args) {
    String name = args.length == 0 ? "friend" : args[0];
    IO.println("Hello, " + name);
}
```

In addition to instance methods, Java 25 still supports `static void main(...)`. And the traditional `public static void main(String[] args)` remains completely valid and is **not replaced or deprecated by JEP 512**.

The files containing the two example methods above are **two separate files** if you want to run both; do not put multiple illustrative snippets into one `.java` file and expect each snippet to act as a separate program. When you want to test `main` selection priority, you can define multiple candidates in one file as shown in the next section.

### 4.2. Which method does the launcher select?

For a compact source file:

1. If there is a valid, accessible `main(String[] args)` method returning `void`, the launcher prioritizes it.
2. If that form is absent, the launcher looks for a valid `main()` returning `void`.
3. If no suitable candidate exists, it cannot be launched.
4. For `static main`, the launcher invokes it directly; for `instance main`, the launcher creates an instance using the implicit class's default constructor before calling it.

Example checking the order:

```java
// ChooseMain.java
void main() {
    IO.println("main without parameters");
}

void main(String[] args) {
    IO.println("main with String[] args: " + args.length);
}
```

When run:

```bash
java ChooseMain.java A B
```

The line printed comes from `main(String[] args)`:

```text
main with String[] args: 2
```

Do not rely on preview versions or assume that any `main` with arbitrary access modifiers will be recognized by the launcher. This documentation focuses on standard declarations with package access and `void` return, which are sufficient for practical exercises.

### 4.3. How do instance methods interact with members?

Because `main` can be an instance method, it accesses instance fields and helpers directly:

```java
// GreetingState.java
String prefix = "Hello";

String format(String name) {
    return prefix + ", " + name + "!";
}

void main(String[] args) {
    String target = args.length > 0 ? args[0] : "Java 25";
    IO.println(format(target));
}
```

In the source code, you do not have to write `new GreetingState()`. The launcher is responsible for creating the instance of the implicit class. This convenience **does not mean Java no longer has objects**: underneath, there is still an object with the `prefix` field, `format` method, and `main`.

## 5. Automatic imports from `java.base` and `java.lang.IO`

### 5.1. Compact files have an implicit `java.base` import

In Java 25, a compact source file automatically imports **public top-level types** in packages exported by the `java.base` module, equivalent to having:

```java
import module java.base;
```

This is backed by **module import declarations** (JEP 511), which is also official in Java 25. With a compact source file, you **do not need to declare** that line yourself.

Example using `List`, `LocalDate`, `Comparator`, and `Collectors` directly without `java.util.*` or `java.time.*` imports:

```java
// Names.java — Java 25 compact source file
void main() {
    List<String> names = List.of("Lan", "Binh", "An");

    var sorted = names.stream()
            .sorted(Comparator.naturalOrder())
            .collect(Collectors.toList());

    IO.println("Run date: " + LocalDate.now());
    IO.println("Sorted names: " + sorted);
}
```

Run:

```bash
java Names.java
```

**Limitation of automatic imports:** it applies only to `public` types in packages exported by `java.base`. It **does not** automatically import all types from all JDK modules or external libraries. For example, `HttpClient` belongs to `java.net.http`, so it must be imported normally:

```java
// HttpTypeDemo.java
import java.net.http.HttpClient;

void main() {
    HttpClient client = HttpClient.newHttpClient();
    IO.println(client.version());
}
```

This example only creates an HTTP client in memory and **makes no network requests**.

In a source file with an explicit `class`, the compact source file automatic `java.base` import is not present by default. You can still explicitly write `import module java.base;` (JEP 511) or `import java.util.List;` depending on project standards.

### 5.2. `IO` in its Java 25 package

`java.lang.IO` provides simple line-based input/output methods, making small programs easy to read:

| Method | Purpose |
| --- | --- |
| `IO.println(value)` | Prints a value followed by a line terminator |
| `IO.print(value)` | Displays a value/prompt |
| `IO.readln(prompt)` | Displays a prompt and reads a line from the console |
| `IO.readln()` | Reads a line from the console |

Example reading a user's name:

```java
// AskName.java
void main() {
    String name = IO.readln("Your name: ");

    if (name == null || name.isBlank()) {
        IO.println("No name entered.");
        return;
    }

    IO.println("Hello, " + name.trim() + "!");
}
```

When input reaches end-of-stream (EOF), `readln` may not return a valid string; the example checks for `null` before processing. For production programs that require detailed control over encoding, streams, I/O errors, and automated testing, `BufferedReader`, `PrintStream`, `Files`, and dedicated I/O APIs remain essential.

**Current rule:** although `IO` resides in `java.lang` (which is imported like common `java.lang` types), **static methods of `IO` are not automatically imported**. The standard call in Java 25 is:

```java
void main() {
    IO.println("Valid in Java 25.");
}
```

If you want to call `println(...)` directly, import it explicitly:

```java
import static java.lang.IO.println;

void main() {
    println("Usable with an explicit static import.");
}
```

Avoid copying old preview examples that use `java.io.IO` or call `println(...)` without a static import. Those examples do not reflect the finalized Java 25 rules.

### 5.3. Implicit imports do not change name resolution rules

Multiple packages can contain types with the same name. When writing code with module imports and encountering an ambiguous name, use a **fully qualified name** or an explicit type import to disambiguate. Do not assume implicit imports mean the compiler magically guesses which type you want when there is a conflict.

Example explicitly specifying a type in a small program:

```java
void main() {
    java.util.List<String> values = java.util.List.of("A", "B");
    IO.println(values.size());
}
```

If code starts using many libraries, third-party dependencies, and complex namespaces, an explicit class/package structure is usually easier to review than trying to minimize import lines.

## 6. Practical guide with a single Java 25 file

### 6.1. Verify the right JDK

**JDK 25** or a newer JDK compatible with the features standardized in Java 25 is required. Both `java` and `javac` must point to the corresponding toolchain.

```bash
java --version
javac --version
```

If the first command shows Java 25 but `javac` is an older version, running source directly might succeed while compiling in an IDE/CI fails. Configure a consistent JDK across your terminal, IDE, and build system.

### 6.2. Write a text line-counting utility

The following code uses `Path`, `Files`, and `List` — types in `java.base` — to read a UTF-8 file and count non-blank lines. It uses `main(String[] args)` because it needs a filename from the command line.

```java
// CountLines.java
void main(String[] args) throws Exception {
    if (args.length != 1) {
        IO.println("Usage: java CountLines.java <file-path>");
        return;
    }

    Path path = Path.of(args[0]);

    if (!Files.isRegularFile(path)) {
        IO.println("Valid file not found: " + path);
        return;
    }

    long count;
    try (Stream<String> lines = Files.lines(path, StandardCharsets.UTF_8)) {
        count = lines.filter(line -> !line.isBlank()).count();
    }

    IO.println("Non-blank lines: " + count);
}
```

Usage:

```bash
java CountLines.java notes.txt
```

`Path`, `Files`, `StandardCharsets`, and `Stream` all belong to packages exported by `java.base`, so no separate `import` is needed in a **compact source file**.

This snippet is a good exercise for small test files. For very large files, a streaming approach like `Files.lines(...)` avoids loading every line into a `List`, and `try-with-resources` ensures the stream is closed. When turning it into an official operational utility, you should add specific `IOException` handling, logging, path policies, and testing against untrusted input.

### 6.3. Compile separately when needed

You do not have to use `java File.java`; you can still run a separate compilation workflow:

```bash
javac CountLines.java
java CountLines notes.txt
```

However, do not tie the implicit class name to an API or plugin contract. For tools requiring a clearly named main class, package namespace, or frameworks that discover entry points via reflection, it is better to **declare an explicit class**.

### 6.4. Signs that you should move to an ordinary class

When an application starts taking on multiple responsibilities or needs reusability, consider transitioning:

- You need to publish an API with stable class/package names for other modules.
- You have multiple entities/value objects, dependency injection, dedicated tests, and adapter layers.
- You need clear build artifacts, lifecycle hooks, logging, and packaging.
- You organize multiple source files under named packages to manage visibility and responsibilities.
- You want integration with Spring Boot, annotation scanning, or build plugins that require named classes.

Gradual transition does not require rewriting logic. Suppose the compact source is:

```java
// Greeter.java
String message(String name) {
    return "Hello, " + name;
}

void main() {
    IO.println(message("Java"));
}
```

You can declare an explicit class and package:

```java
// src/main/java/com/example/tools/Greeter.java
package com.example.tools;

public final class Greeter {
    private String message(String name) {
        return "Hello, " + name;
    }

    public static void main(String[] args) {
        var app = new Greeter();
        IO.println(app.message("Java"));
    }
}
```

The traditional `main` method in the final example is a familiar organizational choice for tooling; **Java 25 still allows instance `main` in explicit classes according to launcher rules**. The goal here is to illustrate the boundary between a standalone learning program and a class with an explicit namespace.

## 7. Misconceptions to avoid when upgrading to Java 25

### 7.1. A compact source file is not JavaScript or JShell

Do not treat a compact source file as a "script mode" where arbitrary statements can sit at the file level. Every method/field is still a member of the implicit class, and the program must obey Java type checking and have a valid `main`.

| Characteristic | Java 25 compact source file | JShell | Explicit Java class |
| --- | --- | --- | --- |
| Common usage form | `.java` file runnable via `java File.java` | Interactive REPL session | Class file in an application |
| Must write enclosing class | No | Not required in snippets | Yes |
| Launchable `main` | Required for compact file | Not needed to enter snippets | Needed if it is an entry point |
| Can contain arbitrary file-level statements | No | Snippets support expressions/statements | No |
| Suitable as a packaged public API | No | No | Yes |
| Auto-imports exported public types of `java.base` | Yes | Has JShell's own import rules | Not automatic just because `class` exists |

If you just want to type a few expressions and observe immediate results, JShell may fit. If you want to save exercises, commit them to Git, and re-run via CLI, compact source files are usually easier to share. For structured systems, explicit classes and packages remain the right choice.

### 7.2. Do not copy old preview behavior

| Commonly seen in older docs | Accurate understanding for Java 25 |
| --- | --- |
| Calling the feature "Unnamed Classes and Instance Main Methods" as unfinished | The official name in Java 25 is **Compact Source Files and Instance Main Methods**, JEP 512 |
| Requiring `--enable-preview` for this feature | **Not required** on JDK 25 when using JEP 512 |
| Mentioning `java.io.IO` | Use `java.lang.IO` |
| Using bare `println("...")` without an import | Use `IO.println("...")` or an explicit static import |
| Thinking `void main()` is only for experimental demos | This `main` form is official |
| Thinking writing a compact file means Java creates no class | The compiler creates an implicit class; it is still JVM bytecode |
| Thinking all packages/modules are auto-imported | Only `java.base` public types in exported packages |

Earlier preview JEPs have value as **design history**, not as the standard for teaching Java 25 API/syntax. When copying examples, always check the Java SE 25 specification or the JDK version in use, especially regarding `IO` and imports.

### 7.3. Distinguishing syntax errors from toolchain errors

| Symptom | Possible cause | How to resolve |
| --- | --- | --- |
| `javac` rejects `void main()` at file level | Older compiler or `--release` lower than 25 | Use JDK 25 toolchain for this lesson |
| `cannot find symbol: IO` | Using pre-Java 25 source/JDK or different compiler config | Check `java --version`, `javac --version`, and target release |
| Calling `println("...")` without import fails | Java 25 does not auto static-import `IO` | Change to `IO.println(...)` |
| `cannot find symbol: List` in an ordinary class | Implicit `java.base` import is only for compact files | Add `import java.util.List;` or `import module java.base;` |
| File only contains `int x = 3;` with no `main` | No launchable `main` in the compact class | Define `void main()` |
| Writing `IO.println(...)` directly outside a method | Putting a statement at the file level | Move the call into `main` |
| Having `package com.example;` in a compact file | Compact compilation units cannot have a package declaration | Convert to an explicit class if a package is needed |
| `new Hello()` in source fails even though `Hello.class` exists | Implicit class name is a tool detail, not referenceable in source | Use an explicit class when `new`/inheritance/reuse is needed |
| Module/classpath error when importing external library | Implicit `java.base` import does not download dependencies or resolve other modules | Configure classpath/module path and proper imports |
| IDE marks red errors while JDK 25 CLI runs | IDE language level/compiler differs from terminal JDK | Align Project SDK, language level, and build toolchain |

**Note on `--release`:** JDK 25 can still compile for older releases, but new Java 25 syntax does not magically become valid under `--release 17` or `--release 21`. Choose the proper target for the JVM your library/application must support; do not accidentally introduce Java 25 syntax into a module that must still compile for Java 17.

### 7.4. When should you not use it?

Consider **explicit classes** for:

- Spring Boot applications with `@SpringBootApplication`, controllers, services, repositories, and component scanning.
- Libraries publishing public types for other consumers.
- JPMS projects with module descriptors and intentionally exported packages.
- Multiple programs sharing a workspace needing conventions, test fixtures, and specific extension points.
- Systems where build plugins, reflection, or deployment descriptors must reference the main class by a stable name.

This does not contradict modern Java 25: **the new feature provides a concise option**, while classes/packages/modules remain the primary way to organize large applications. You should not propose converting stable production codebases to compact files merely to reduce line count.

## 8. Practice exercises: choosing the right source form

### 8.1. Exercise 1 — Introductory program

Write `Welcome.java` with a `void main()`, read the user's name using `IO.readln(...)`, check for empty input, and print a greeting using `IO.println(...)`. Run it with `java Welcome.java`.

**Completion criteria:** no `class`, no `--enable-preview`, and handles missing name input without throwing `NullPointerException`.

### 8.2. Exercise 2 — Reading command-line arguments

Create `Sum.java` that reads two integers from `String[] args` and prints their sum. Check the argument count and report a meaningful error if `Integer.parseInt` throws `NumberFormatException`.

Suggested skeleton:

```java
// Sum.java
void main(String[] args) {
    if (args.length != 2) {
        IO.println("Usage: java Sum.java <a> <b>");
        return;
    }

    try {
        int left = Integer.parseInt(args[0]);
        int right = Integer.parseInt(args[1]);
        IO.println("Sum: " + Math.addExact(left, right));
    } catch (NumberFormatException ex) {
        IO.println("Both arguments must be valid integers.");
    } catch (ArithmeticException ex) {
        IO.println("Sum exceeds int range.");
    }
}
```

Run:

```bash
java Sum.java 7 35
```

Expected output:

```text
Sum: 42
```

This exercise confirms that `main(String[] args)` can be an **instance method** without writing `public static`.

### 8.3. Exercise 3 — Automatic vs. explicit imports

Create a compact `Today.java` to print `LocalDate.now()` and a `List.of("A", "B")` without writing any `import`. Then try using `HttpClient` from `java.net.http`: add `import java.net.http.HttpClient;`. Explain why the JDK has the `HttpClient` class yet it does not appear via the implicit `java.base` import.

**Completion criteria:** distinguish `java.base` (auto-imported in compact files) from another JDK module (must be imported and needs an appropriate module/classpath environment).

### 8.4. Exercise 4 — Refactoring into a structured program

Start with `Greeter.java` having only `String message(String)` and `void main()`. Then move it into `package com.example.tools`, declare `class Greeter`, extract the logic into a method with appropriate access visibility, and verify the build/entry point.

Comparison:

- Compact files reduce initial boilerplate declarations.
- Explicit classes clarify API names and packages.
- Both are valid Java 25; choose based on scale and purpose.

### 8.5. Self-check questions

1. Starting in Java 25, which JEP finalized compact source files and instance `main`?
2. Does a file with `void main() { IO.println("Hi"); }` require `--enable-preview` on JDK 25?
3. If a program does not write `class`, is there really no class at runtime on the JVM?
4. Which package and module does a compact source file belong to?
5. Can you instantiate the implicit class with `new Hello()` directly in source code?
6. Why can `List` be used without an import while `java.net.http.HttpClient` requires an import?
7. In Java 25, what is the difference between `IO.println("A")` and `println("A")` without an explicit static import?
8. When both a valid `void main()` and `void main(String[] args)` exist, which method does the launcher choose?
9. How does running `java Hello.java` differ in purpose from writing `void main()`?
10. When putting code into a Spring Boot application or publishing a multi-package library, should you choose a compact source file or an explicit class, and why?

## 9. Official documentation and scope of application

This lesson uses the **official rules of Java 25**. For verification when upgrading a toolchain or performing code reviews, read directly:

- **JEP 512 — Compact Source Files and Instance Main Methods:** https://openjdk.org/jeps/512
- **Oracle Java SE 25 Language Guide — Compact Source Files and Instance Main Methods:** https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html
- **Java SE 25 Language Changes by Release:** https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html
- **Java Language Specification, Java SE 25 — `7.3 Compilation Units:** https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.3
- **Java Language Specification, Java SE 25 — `8.1.8 Implicitly Declared Classes:** https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.1.8

The core rules to keep in mind when writing Java 25 code are: **a compact source file has an implicit class and a valid `main`; that class resides in the unnamed package; `java.base` is auto-imported according to module import rules; and simple I/O uses `java.lang.IO` via the explicit class name or an explicit static import**. These capabilities are finalized and well-suited for teaching and writing modern small Java programs.

There is no need to relearn obsolete preview syntax to write Java 25. As a system grows into a multi-module application or public named API, continue using classes, packages, and modules according to standard design, while keeping Java 25's compact capabilities for small programs and practical utilities.
