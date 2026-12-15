# Structure of Compact Source Files, Implicitly Declared Classes, and Scope of Use

## Learning Objectives

A **compact source file** is a way to write a Java program without explicitly declaring an enclosing class. In Java 25, the compiler generates an **implicitly declared class** to contain the methods, fields, and member types appearing in the file. This style helps developers focus on algorithms and small examples while the program continues to use Java's class, method, and JVM model.

This became an **official feature in Java 25** under **JEP 512 — Compact Source Files and Instance Main Methods**; it is no longer in preview and does not require `--enable-preview`. This lesson belongs to the **Compact Source Files** chapter of the **JAVA_VERSION_JAVA25** module. The content uses only features still applicable in modern Java, specifically the rules finalized in Java 25; it does not use syntax from earlier preview releases.

After completing this lesson, you will be able to:

1. Identify the structure of a compact source file and distinguish it from an ordinary Java file.
2. Explain the properties of the generated implicit class, which members are permitted, and why the class's name cannot be referenced in source code.
3. Write and run programs using `void main()`, `void main(String[] args)`, and other valid `main` forms in Java 25.
4. Use types automatically imported from the `java.base` module and the `java.lang.IO` class with valid Java 25 syntax.
5. Know when to use a compact source file and when to transition to explicitly declared classes, packages, and modules.
6. Avoid common errors involving name scope, constructors, imports, JDK versions, and builds.

> **Practice requirement:** use **JDK 25 or later**, which supports JEP 512. Verify your Java 25 environment with both `java -version` and `javac -version`. The examples are standalone programs; no third-party libraries are required.

## 1. The problem compact source files solve

A small Java program in the traditional structure:

~~~java
public class Hello {
    public static void main(String[] args) {
        System.out.println("Hello Java!");
    }
}
~~~

When just starting out, learners immediately encounter `public`, `class`, `static`, and `String[] args`, even when the goal is only to print one line of text. Java 25 supports writing:

~~~java
// Hello.java — Java 25 compact source file
void main() {
    IO.println("Hello Java!");
}
~~~

Run directly in the directory containing the file:

~~~bash
java -version
java Hello.java
~~~

Output:

~~~text
Hello Java!
~~~

There is no `class` keyword, yet this **is still a Java program with a class**. The compiler treats the members in the file as the body of an implicitly declared class. Java does not switch to a "functions outside classes" execution model like some other languages.

This syntax fits learning examples, small scripts, algorithm tests, API checks, and simple command-line utilities. It does not replace software design techniques such as packages, modules, public classes, dependency control, or testing as a system grows.

## 2. Structure of a compact source file

A compact source file typically looks like:

~~~text
[import ...;]                       (optional)

[fields / helper methods / member types]
launchable main method
[fields / helper methods / member types]
~~~

According to the Java 25 Java Language Specification (JLS), a **compact compilation unit** has the following characteristics:

- It may begin with `import` statements.
- The remainder consists of **class member declarations**: fields, methods, and member classes or interfaces.
- There must be **at least one declared method**, and the implicit class must have **at least one launchable `main`**.
- There is no `package` declaration naming this file; the implicit class belongs to the **unnamed package**.
- There is no enclosing `class X { ... }` declaration syntax.

Example `Greeting.java`:

~~~java
// Greeting.java
String prefix = "Hello";

String greet(String name) {
    return prefix + ", " + name + "!";
}

void main(String[] args) {
    String name = args.length == 0 ? "Java 25" : args[0];
    IO.println(greet(name));
}
~~~

Run:

~~~bash
java Greeting.java
java Greeting.java Minh
~~~

Respective outputs:

~~~text
Hello, Java 25!
Hello, Minh!
~~~

In this example, `prefix` is an **instance field** of the implicit class, `greet` is an **instance method**, and `main` is also an **instance method**. They belong to a single object instantiated by the launcher when running the program.

### 2.1. Visualizing the implicit class

Conceptually, the example above resembles the following structure:

~~~java
final class Greeting {
    String prefix = "Hello";

    String greet(String name) {
        return prefix + ", " + name + "!";
    }

    void main(String[] args) {
        String name = args.length == 0 ? "Java 25" : args[0];
        IO.println(greet(name));
    }
}
~~~

**This is only an explanatory model.** In a compact source file, the source code does not declare the name `Greeting`. The host system chooses the generated class name, typically based on the filename when using the JDK on a filesystem; this name **does not become an identifier that can be referenced in the file's Java source code**.

Additionally, `void main(String[] args)` on a named class is also a launchable `main` form in Java 25. **Instance main methods** apply to Java programs in general, whereas **compact source files** are the mechanism that omits the enclosing class declaration.

### 2.2. Declaring member types

A compact source file can still contain **member types**:

~~~java
// Cart.java
record Item(String name, int quantity) {}

int totalQuantity(List<Item> items) {
    return items.stream()
            .mapToInt(Item::quantity)
            .sum();
}

void main() {
    List<Item> cart = List.of(
        new Item("Pen", 2),
        new Item("Notebook", 3)
    );
    IO.println("Total quantity: " + totalQuantity(cart));
}
~~~

Here `Item` is a **member record** of the implicit class, not an independent top-level record. `List` and `Stream`/related APIs belong to `java.base`, so their simple names can be used without explicit imports in a compact source file (see section 5).

Member types help organize small examples. When a type needs to be used by multiple packages/modules as a stable API, extract it into an explicitly declared type in an appropriate package.

## 3. Actual characteristics of an implicitly declared class

When encountering a compact source file, Java 25 implicitly declares a **top-level class** with rules defined by the JLS.

| Property | Java 25 rule | Meaning when writing code |
|---|---|---|
| Kind | Implicitly declared top-level class | Methods/fields still belong to a class |
| Inheritance | Class is **`final`** | Cannot design subclasses inheriting from it |
| Superclass | `java.lang.Object` | Has ordinary Java object semantics |
| Implemented interfaces | No direct superinterfaces | Cannot put `implements` on the implicit class |
| Package | **Unnamed package** | Cannot be used as a public type for named packages |
| Class access level | Package access | The class is not declared `public` |
| Class name | Chosen by the host system | Cannot use this name as a reference in Java source |
| Constructor | One **no-argument default constructor** | Cannot declare custom constructors for the implicit class |
| Members | Fields, methods, member classes/interfaces | Can use `static`, `private`, etc., on members where valid |
| Entry point | Must declare a `main` candidate | Cannot have a compact source file containing only utility functions |

An important distinction is that **the scope of the implicit class's name is empty** (*the implicit class declaration is never in scope*). Even though the compiler generates a class file, source code cannot write:

~~~java
// Invalid example in a compact source file:
// Cannot rely on the filename to use the implicit class's name.
void main() {
    Greeting instance = new Greeting();  // ERROR
}
~~~

This explains why a compact source file should not be treated as a way to declare a utility class for other classes to `new`, `extends`, or import. It is designed primarily for **standalone programs or entry points**, not as a reusable data-type API.

Conversely, because an instance still exists inside the implicit class, `this` and member method references can be used:

~~~java
String format(String text) {
    return "[" + text.trim() + "]";
}

void main() {
    List<String> values = List.of("  A ", " B  ");
    values.stream()
            .map(this::format)
            .forEach(IO::println);
}
~~~

`this::format` is valid because it points to an instance method of the implicit class's object. You do not need to know the class's name.

## 4. What is allowed in the file

A compact source file accepts **class members**, not arbitrary executable statements placed directly outside methods.

| Construct outside `main` | Valid? | Explanation |
|---|---|---|
| `int count = 0;` | Yes | Instance field |
| `static final int LIMIT = 10;` | Yes | Static field |
| `String format(String s) { ... }` | Yes | Instance method |
| `static int square(int x) { ... }` | Yes | Static method |
| `record Point(int x, int y) {}` | Yes | Member record |
| `class Helper { ... }` | Yes | Member class of the implicit class |
| Standalone `IO.println("Hello");` | **No** | Statements must be inside a method or valid block |
| `package com.example;` | **No** | Compact compilation unit does not accept package declarations |
| Constructor of the implicit class itself | **No** | No class name to declare a constructor |
| Standalone initializer block `{ ... }` | **No** | Compact unit does not allow instance initializers on the implicit class |
| Static initializer `static { ... }` | **No** | Compact unit does not allow static initializers on the implicit class |

Invalid example placing a statement at file level:

~~~java
// Invalid.java — INVALID
IO.println("Run immediately");  // Cannot place a statement here

void main() {}
~~~

Correct way:

~~~java
void main() {
    IO.println("Run immediately");
}
~~~

If state initialization is needed, you can use a **field initializer**:

~~~java
int initial = 10;
int twice(int value) {
    return value * 2;
}

void main() {
    IO.println(twice(initial));  // 20
}
~~~

For complex programs needing constructors, lifecycles, inheritance, or explicitly named top-level classes, **ordinary classes** are the more suitable tool.

## 5. Automatic imports from `java.base` in Java 25

Every compact source file implicitly has the effect equivalent to:

~~~java
import module java.base;
~~~

This mechanism imports on demand the **public top-level classes/interfaces** in packages exported by the `java.base` module. As a result, beyond `String` in `java.lang`, you can directly use many types such as:

- `List`, `Map`, `Set`, `ArrayList`, `HashMap` from `java.util`.
- `Stream`, `Collectors` from `java.util.stream`.
- `Path`, `Files` from `java.nio.file`.
- `LocalDate`, `Instant`, `Duration` from `java.time`.

Example `Inventory.java`:

~~~java
void main() {
    Map<String, Integer> quantities = Map.of(
        "pen", 4,
        "notebook", 2
    );

    int total = quantities.values().stream()
            .mapToInt(Integer::intValue)
            .sum();

    IO.println("Items: " + quantities.keySet());
    IO.println("Total quantity: " + total);
}
~~~

There is no import for `Map` or `Stream` in the file, yet Java 25 resolves them because they are exported from `java.base`.

**Limitation:** auto-import **does not mean the entire JDK or every library on the classpath is imported**. For example, `java.net.http.HttpClient` belongs to the `java.net.http` module, not `java.base`, so it must be imported explicitly when used.

~~~java
import java.net.http.HttpClient;

void main() {
    HttpClient client = HttpClient.newHttpClient();
    IO.println("HTTP client created: " + client);
}
~~~

If you need to use multiple types with colliding simple names, import explicitly or write the **fully qualified name** to avoid ambiguity. Automatic imports do not alter the visibility or accessibility of types belonging to other modules.

### 5.1. Distinguishing compact source files and ordinary source files

| Feature | Compact source file | Ordinary source file |
|---|---|---|
| Enclosing class declaration | Omitted | Must declare the corresponding top-level types |
| Named `package` | Not allowed | Allowed |
| `java.lang.*` import | Present by default | Present by default |
| Import of all packages exported by `java.base` | **Automatic** | Not automatic; `import module java.base;` can be used in Java 25 |
| Main class name | Chosen by host, not referenceable in source | Declared by the author |
| Suitability as a public library API | Not suitable | Suitable when designed with proper packages/modules |

**Module import declarations** are a separate feature (**JEP 511**, official in Java 25). They can be written explicitly in ordinary source files where appropriate; in compact source files, `java.base` is already imported automatically, so you do not need to repeat it just to use `List` or `LocalDate`.

## 6. `java.lang.IO` is the current API; do not use old preview syntax

Java 25 provides the **`java.lang.IO`** class for simple console operations. Several methods:

| Method | Purpose |
|---|---|
| `IO.println(value)` | Prints a value and moves to a new line |
| `IO.print(value)` | Prints a value to the console |
| `IO.readln(prompt)` | Displays a prompt and reads a line from the console |

Interactive example:

~~~java
void main() {
    String name = IO.readln("Your name: ");
    IO.println("Hello, " + name + "!");
}
~~~

**Important Java 25 rule:** `java.lang.IO` is visible automatically because it resides in `java.lang`, but **the static methods of `IO` are not automatically static-imported**. Use `IO.println(...)`, `IO.readln(...)`, or add an explicit static import:

~~~java
import static java.lang.IO.println;

void main() {
    println("Explicitly static-imported");
}
~~~

Earlier preview documentation used different forms for IO. For **finalized Java 25**, use `java.lang.IO` and prefix method names with `IO.` unless using an explicit static import.

`System.out.println` remains a valid Java API. `IO` is a convenient option for simple console input/output, not a replacement for logging systems, buffered I/O, or error handling in large applications.

## 7. `main` selection rules in Java 25

Starting in Java 25, a `main` method can be **static** or **instance**, take a `String[]`/`String...` parameter or no parameters, and need not be `public`. The selected method must return `void` and have sufficient access for the launcher to invoke it.

Launchable forms:

~~~java
// Mutually exclusive alternatives, DO NOT place all in the same file:
void main() { /* ... */ }
~~~

~~~java
void main(String[] args) { /* ... */ }
~~~

~~~java
static void main() { /* ... */ }
~~~

~~~java
public static void main(String[] args) { /* ... */ }
~~~

Do not use `private void main()` as an entry point: a private method is not a launchable `main` candidate. A compact source file without a valid `main` candidate will fail compilation.

### 7.1. What if both `main` forms are present?

Java 25 selects the `main` with **a single `String[]` parameter** first. Only if no such candidate exists does it select `main()`. Example:

~~~java
void main() {
    IO.println("No parameters");
}

void main(String[] args) {
    IO.println("Argument count: " + args.length);
}
~~~

When running `java ChooseMain.java A B`, the program selects `main(String[] args)` and prints:

~~~text
Argument count: 2
~~~

Having two methods with the same name here is **overloading**, not two entry points executed sequentially. Do not rely on the declaration order of methods to determine which one is invoked.

### 7.2. How is an instance `main` executed?

When the launcher selects an **instance `main`**, the runtime instantiates the corresponding class via its no-argument constructor before invoking the method. For a compact source file, this default constructor is implicitly declared.

~~~java
int times = 0;

void main() {
    times++;
    IO.println("Instance invocation count: " + times);
}
~~~

A normal launch produces:

~~~text
Instance invocation count: 1
~~~

Do not mistake `times` for a global top-level variable: it is an **object field**. Nor should you infer from this example that all `main` methods are instance methods; a program can still declare a static `main`.

## 8. From compact source file to a file with an explicit class

Syntactic brevity does not mean a program must stay in a single file forever. When you need packages, dedicated unit tests, public APIs, or shared types, you can transition the program to an explicit class.

**Initially — `Report.java` in compact form:**

~~~java
String summary(List<Integer> values) {
    int sum = values.stream().mapToInt(Integer::intValue).sum();
    return "Total: " + sum;
}

void main() {
    IO.println(summary(List.of(3, 5, 7)));
}
~~~

**Later — declaring a class and package:**

~~~java
package com.example.report;

import java.util.List;

public final class Report {
    String summary(List<Integer> values) {
        int sum = values.stream().mapToInt(Integer::intValue).sum();
        return "Total: " + sum;
    }

    public static void main(String[] args) {
        Report report = new Report();
        IO.println(report.summary(List.of(3, 5, 7)));
    }
}
~~~

In the second version:

- There is a **named package**, allowing clear organization and distribution of the class.
- `List` is imported explicitly; ordinary source files do not auto-import all packages from `java.base`.
- `main` uses the familiar static form, convenient for integrating with traditional launchers/builds; this is **not mandatory** in Java 25.
- Reusable components such as domain models, services, or libraries can be extracted into separate classes/interfaces and tested independently.

Evolving from compact to ordinary source does not change fundamental Java principles such as type checking, visibility, exception handling, or resource management.

## 9. When should you use or avoid compact source files?

| Scenario | Assessment | Why |
|---|---|---|
| Learning variables, conditionals, loops, collections | **Highly suitable** | Removes class syntax unrelated to the lesson |
| Short examples explaining Java 25 APIs | **Suitable** | Runs directly with minimal boilerplate |
| Single-file CLI utility without a public API | **Potentially suitable** | Simple entry point, easy access to `args` |
| Testing algorithms or local file operations | **Potentially suitable** | Can use `Path`, `Files` from `java.base` |
| Library consumed by multiple packages/modules | **Not suitable** | Implicit class has no referenceable name, cannot form a public API |
| Multi-module application with clear boundaries | **Prefer explicit classes/packages/modules** | Requires namespaces, dependency management, and stable APIs |
| Frameworks relying on class naming, annotations, and code generation | **Consider carefully** | Lack of an explicitly named class makes integration structure hard to control |
| Classes requiring inheritance or custom constructors | **Not suitable** | Implicit class is `final` and has no user-declared constructors |

Compact source files are a tool for **programming in the small**. When a program becomes a component used by multiple teams and requires a clear lifecycle/namespace, designing with explicit classes is usually more maintainable.

### 9.1. Do not equate them with other mechanisms

- **Single-file source-code launcher** is the mechanism for running a `*.java` file directly with `java File.java`; it can run both ordinary source files and compact source files. It is a **launch mechanism**, not the definition of compact syntax.
- **JShell** is an interactive tool for entering Java snippets with its own session rules; it is not synonymous with a compact compilation unit in a file.
- **Local variables** inside methods still have block scope as in normal Java; fields outside `main` belong to the implicit class and are not global variables.
- **Unnamed package** is a package without a name, distinct from a **named package** declared with `package ...;`. Do not use compact source files as a substitute for the JPMS model in large applications.
- **Compact constructor** of a `record` is a completely different concept; it has nothing to do with the word "compact" in compact source files.

## 10. Typical errors and how to fix them

| Symptom | Cause | Fix |
|---|---|---|
| `javac` reports invalid syntax on `void main()` | Using too old a JDK or unsupported compiler | Check `javac -version`, run JDK 25+ |
| `cannot find symbol: println` | Using bare call from old previews | Change to `IO.println(...)` or an explicit static import |
| `cannot find symbol: IO` | Not using JDK 25+ or wrong API/toolchain configuration | Check Java home, version, and compile options |
| Code placing `IO.println(...)` outside a method fails to compile | Compact units accept class members, not top-level statements | Move the statement inside `main` or a method |
| Placing `package x.y;` before `void main()` fails | Compact units belong to the unnamed package | Convert to an ordinary class if a named package is needed |
| Cannot use generated class name in Java source | Scope of implicit class name is empty | Declare an explicit class if a type reference is needed |
| Cannot declare constructor or `extends` | Implicit class is generated with fixed rules | Switch to an ordinary class |
| Methods exist, but program fails to launch | No valid `main` candidate | Declare `void main()` or `void main(String[] args)` |
| Types outside `java.base` fail to resolve | Auto-import covers only `java.base` | Import the specific type/module and configure module path |
| `java File.java` and `javac File.java` behave unexpectedly differently | Running different JDKs/toolchains | Check `java -version`, `javac -version`, and executable paths |

When an example from older documentation requires `--enable-preview` for compact source files or uses `java.io.IO`, update it to the **official Java 25 rules** rather than retaining preview syntax that has changed.

## 11. Comprehensive practice exercises

### Exercise A — Structural analysis

Given `Sales.java`:

~~~java
List<Integer> prices = List.of(100, 200, 50);

int sum() {
    return prices.stream().mapToInt(Integer::intValue).sum();
}

void main() {
    IO.println("Revenue: " + sum());
}
~~~

Explain:

1. Why is `prices` an instance field rather than a local variable?
2. Why can `List` be used without `import java.util.List;`?
3. Where does the implicit class's constructor come from?
4. Why can you not call `new Sales()` in this source code to instantiate an object by filename?
5. If `sum()` needs to be exported as an API for another module, how should the structure be changed?

### Exercise B — Program reading arguments

Create `Discount.java` using only compact syntax:

~~~java
int percent = 10;

int discounted(int price) {
    return price * (100 - percent) / 100;
}

void main(String[] args) {
    if (args.length != 1) {
        IO.println("Usage: java Discount.java <price>");
        return;
    }

    int price = Integer.parseInt(args[0]);
    IO.println("Discounted price: " + discounted(price));
}
~~~

Run:

~~~bash
java Discount.java 200
~~~

Expected output:

~~~text
Discounted price: 180
~~~

Extension exercise: handle `NumberFormatException`, reject negative prices, and convert `Discount` into an ordinary class with a package. The ordinary class version's output must match the compact version for valid inputs.

### Exercise C — Verifying `main` overloads

In `Launch.java`, declare both `void main()` and `void main(String[] args)`. Run with and without arguments, then explain why Java 25 always prioritizes the method taking `String[]` if that candidate exists.

Try changing `main(String[] args)` to `private void main(String[] args)` and observe how the launcher selects the remaining candidate. If only private methods remain, the implicit class has no valid `main` candidate.

### Exercise D — Confirming package limitations

Try adding `package training;` to a compact source file. Record the compilation error, then refactor into an ordinary class with `package training;` and appropriate `import` statements. State the benefits of package boundaries and why compact source files do not replace overall Java application architecture.

## 12. Checklist for applying in modern projects

When deciding to use a compact source file, check:

- **Version:** JDK/toolchain set to Java 25+; the feature is official, so no preview flag is needed.
- **Purpose:** primarily a standalone entry point, lesson, or small tool.
- **Structure:** no package statement, has a valid `main` candidate, declares only class members.
- **API:** if public types, inheritance, constructors, or named packages are needed, use ordinary classes.
- **Console I/O:** use `IO.println`/`IO.readln` under the `java.lang.IO` namespace.
- **Imports:** `java.base` is automatic in compact files; other modules must still be imported and configured accordingly.
- **Testing:** verify direct execution with `java File.java` and outputs for input arguments; for long-lived libraries, extract logic into named classes for unit testing.
- **Maintainability:** do not depend on the implementation-generated class file name as a public API.
- **Current conventions:** avoid copying pre-Java 25 preview syntax without updating it.

## Official References

- [JEP 512 — Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512): the finalized proposal in Java 25, its goals and language structure.
- [Oracle Java SE 25 — Compact Source Files and Instance Main Methods](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html): guide to writing and running compact source files, members, auto-imports, and `IO`.
- [Java Language Specification SE 25 §7.3 — Compilation Units](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.3): syntax of compact compilation units and `java.base` imports.
- [Java Language Specification SE 25 §8.1.8 — Implicitly Declared Classes](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.1.8): properties and limitations of implicit classes.
- [Java Language Specification SE 25 §12.1.4 — Invoke a main Method](https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html#jls-12.1.4): `main` candidates and entry point selection rules.
- [Oracle Java Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): comparison of JEP 512 and official Java 25 features.
