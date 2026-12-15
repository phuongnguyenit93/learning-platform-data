# The Small-Program Problem and the Path to Named Classes

> **Chapter:** Compact Source Programs — **JAVA_VERSION_JAVA23**. This lesson examines a practical problem: writing small programs quickly with minimal ceremony **without creating a separate Java language**, and then growing them into **named classes, packages, project structure, and tests** as requirements expand. The focus is on **compact source files**, **instance `main`**, automatic imports, and source upgrade steps that preserve behavior.

**Currency (29/11/2026):** This capability was introduced in **JDK 21 (JEP 445, preview)**, second preview in **JDK 22 (JEP 463)** and third preview in **JDK 23 (JEP 477)**, continued in **JDK 24 (JEP 495, fourth preview)**, and then became **official (final) in JDK 25 via JEP 512: Compact Source Files and Instance Main Methods**. On **JDK 25–27**, `--enable-preview` is not needed. The main examples use **final syntax**; JDK 23 differences are noted solely to read/migrate legacy code, and **putting JDK 23 preview binaries into current systems is not recommended**.

## 1. Objectives and Deliverables of This Lesson

After this lesson, you will be able to:

1. Explain why small programs do not yet need `public class`, `static`, `String[] args`, or a package hierarchy.
2. Write a **compact source file** containing instance fields, helper methods, and `void main()`/`void main(String[] args)`.
3. Distinguish a **compact source file** from a **regular source file with an explicit named class**.
4. Know that the compiler's **implicitly declared class** is still a real Java class, though it cannot be referenced by name directly in source.
5. Run `java Example.java` (source-file mode) or compile with `javac` and then run the compiled class.
6. Use `java.lang.IO` from JDK 25+ and distinguish it from the JDK 23/24 preview `java.io.IO`.
7. Understand **automatic import** of public top-level types belonging to packages exported by `java.base` in a compact source file.
8. Spot import errors after transitioning to a **named class**, because automatic module import no longer applies.
9. Wrap fields/methods in `public final class`, keeping instance `main` when the minimum Java floor is **25+**.
10. Transition to `public static void main(String[] args)` to support stable Java **21/23** without enabling preview.
11. Move from a single source file to packages, service classes, and reusable tests.
12. Read arguments, validate input, and report errors clearly.
13. Run smoke tests, check version/compiler targets, and create an executable JAR when needed.
14. Know situations where compact source files **should not** be used: public libraries, dependencies from named packages, modules, reusable APIs.
15. Diagnose `cannot find symbol`, `NoSuchMethodError`, `UnsupportedClassVersionError`, `main method not found`, and preview mismatches.

**Prerequisites:** The main compact source file examples use **JDK 25 or newer** with `java`/`javac`. To run the compatible Java 21/23 conversion version, use a compiler supporting `--release 21` and an appropriate runtime. No external dependencies are required.

## 2. The Problem: Does a 10-Line App Need So Much Ceremony?

A classic Java program begins like this:

~~~java
public class Hello {
    public static void main(String[] args) {
        System.out.println("Hello, World!");
    }
}
~~~

This remains **an accurate, stable, and often appropriate way to write** in production. However, beginners or authors of quick tests encounter `class`, `public`, `static`, and `String[]` before writing actual logic.

On **JDK 25+**, the same goal can be written in a file `Hello.java`:

~~~java
void main() {
    IO.println("Hello, World!");
}
~~~

Run:

~~~shell
java Hello.java
~~~

Output:

~~~text
Hello, World!
~~~

This is **not JavaScript/Python**, not a script engine, and not arbitrary top-level statement syntax. `void main()` is **a method**, and the compiler automatically generates an **implicitly declared enclosing class** so that the method belongs to a Java class.

### Both Entry Styles Are Valid

| Requirement | Suitable Starting Approach |
|---|---|
| Quick algorithm check, single file | Compact source file and `void main()` |
| Beginner practicing loops/lists | Compact source file, helper methods appear gradually |
| Small CLI running on JDK 25+ | Compact file or explicit class depending on scope |
| Application with packages, multiple modules, and tests | Explicit **named class** |
| Public library/API reused by other classes | Named class with clear contract |
| Must run on Java 21/23 **without preview** | Named class + classic `public static main` |

**Principle:** A compact Java source is a **starting point**, not a mold forcing every program to stay in one file forever.

## 3. Version Map and Supported Features

| Version | Name / Status in That Release | I/O Mechanism in Compact Programs | How to Apply |
|---|---|---|---|
| **Java 21** | JEP 445 — **Unnamed Classes and Instance Main Methods**, preview | Do not treat current `IO.println` as a standard 21 API | For historical study only; for stable code use classic main |
| **Java 22** | JEP 463 — **Implicitly Declared Classes and Instance Main Methods**, second preview | API/convenience changed across previews | Do not retain preview source/binaries as final API |
| **Java 23** | JEP 477 — **Third Preview** | `java.io.IO` and `println(...)` implicitly static-imported in implicit class | Use exact JDK 23 + preview for study, **do not apply raw syntax to JDK 25+** |
| **Java 24** | JEP 495 — **Simple Source Files and Instance Main Methods**, fourth preview | Still used automatic `java.io.IO` and `println(...)` per preview | Only the preview before final |
| **Java 25** | **JEP 512 — Compact Source Files and Instance Main Methods, FINAL** | **`java.lang.IO`**; call `IO.println(...)` explicitly | **Prefer for JDK 25+ code**, no preview |
| **Java 26–27** | Final feature remains | `java.lang.IO` continues to be supported | Follow standard JLS/API of the JDK being run |

This timeline shows **you cannot teach a JDK 23 preview example as-is and label it “modern Java”**: the I/O invocation style has changed.

### When Do You Still Need to Care About Java 23?

- When reading `JEP 477` lesson source and wanting to understand the originating idea.
- When reviewing code using implicit `println(...)`/`readln(...)` on JDK 23 preview that needs upgrading to JDK 25+.
- When writing a migration guide that must distinguish **preview source** from **final API**.
- When learning other Java 23 features that were already final, such as **Javadoc Markdown (JEP 467)**, which did not require preview.

**Do not use `--enable-preview` for JDK 25+ just because an old Java 23 lesson had that flag**. Preview flags serve preview features **belonging to that specific compiler/runtime version**.

## 4. What Is a Compact Source File Really?

In Java, a method cannot exist outside every class. When the compiler sees a compilation unit with **methods/fields not placed inside an explicit class declaration** per compact syntax, it creates an **implicitly declared class** containing those members.

~~~mermaid
flowchart LR
    A["CompactScores.java"] --> B["Field scores"]
    A --> C["Method eligible()"]
    A --> D["Instance void main()"]
    B --> E["Implicitly declared class"]
    C --> E
    D --> E
    E --> F["JVM launches main()"]
~~~

Per Java SE 25/JLS, the implicitly declared class has these traits:

- Is a **top-level final class** in the **unnamed package**.
- Extends `java.lang.Object`, implements no interfaces.
- Has a **default no-argument constructor**; no other constructor can be declared in compact source.
- Has the fields/methods and elements declared in the compact file as **class members**.
- **Cannot be referenced in Java source by that class's name**, even though the compiler/launcher may use a filename-based name as an **implementation detail**.
- Must have a **launchable `main` method** to fulfill its role as a program.
- Can use `this` in instance methods and fields, just like instance members in an explicit class.

### A Variable at the Top of the File Is a Field, Not a Global Variable

~~~java
int counter = 0;

void increase() {
    counter++;
}

void main() {
    increase();
    IO.println(counter);
}
~~~

`Counter.java` on JDK 25+ has an **instance field `counter`**, an instance method `increase`, and instance `main`; it does not create a global variable independent of an object.

**Do not infer that any Java file can arbitrarily drop `class` or `package`.** Compact syntax is for a specific kind of compilation unit, and the implicit class lives in the **unnamed package**. When needing a named package/module, use an explicit class.

## 5. Flexible Entry Points: Which `main` Is Selected?

Starting in Java 25, the Java launcher supports **instance main** in both compact source files and explicit named classes.

Forms launchable if the method returns `void` and has suitable access:

~~~java
void main() {
    IO.println("No arguments");
}
~~~

~~~java
void main(String[] args) {
    IO.println("Args count=" + args.length);
}
~~~

In an explicit class there is also:

~~~java
public static void main(String[] args) {
    System.out.println("Classic entry point");
}
~~~

### Key Rules

1. A `main` candidate with **one `String[]`/`String...` parameter** takes priority over a **parameterless** candidate.
2. After selecting the method, if it is `static`, it is called directly.
3. If it is an **instance main**, the launcher **instantiates an object** via a valid no-argument constructor and invokes the method on that object.
4. `public`, `protected`, or **package-private** access can be used; `private main` **is not a launch candidate**.
5. Return type must be `void`, not `int` or `String`; the method may have a `throws` clause.
6. If there is no valid `main` candidate or instantiation fails when needed, launch fails.

### Experimenting With Overload Selection Order

File `MainChoice.java`:

~~~java
void main() {
    IO.println("no-arg");
}

void main(String[] args) {
    IO.println("array-length=" + args.length);
}
~~~

Run:

~~~shell
java MainChoice.java
java MainChoice.java x y
~~~

Respective results:

~~~text
array-length=0
array-length=2
~~~

**Not an error:** Both overloads can coexist; **`main(String[])` is always prioritized** even when the user passes no arguments. Only when no `String[]` candidate exists does the launcher consider `main()`.

## 6. I/O: Differences Between Java 23 Preview and Java 25 Final

This is the **most important upgrade trap** for compact programs.

### Java 23/24 Preview — For Historical Understanding Only

Examples in JDK 23 guides used:

~~~java
void main() {
    println("Hello");
}
~~~

At the time of **JEP 477**:

- The system had a preview helper **`java.io.IO`**.
- Compact/implicit classes had an **implicit static import** of those helper methods, so `println(...)` was called unqualified.
- This is **not the final contract of Java 25+**.

### Java 25+ Final — The Style to Use

~~~java
void main() {
    IO.println("Hello");
}
~~~

From **JEP 512**:

- The `IO` API was moved to **`java.lang.IO`**, a standard public final class starting in Java 25.
- `java.lang` is implicitly imported in every Java source file, including **named classes**, so writing `IO.println(...)` requires no `import java.lang.IO;`.
- The **static methods** `println`, `print`, `readln` **are no longer auto-imported** specifically for compact source files.
- If you insist on calling `println(...)` directly, you must **explicitly declare `import static java.lang.IO.println;`** or use another normal static import mechanism, rather than relying on preview convenience.
- The current implementation is based on `System.out`/`System.in`, instead of the `java.io.Console`-based implementation in the preview.

### A Migration Table

| Old Preview Source | Recommended in Java 25–27 |
|---|---|
| `println("Hi");` without import | `IO.println("Hi");` |
| `print("Name: ");` without import | `IO.print("Name: ");` |
| `readln("Name: ");` without import | `IO.readln("Name: ");` |
| `java.io.IO` (preview) | **`java.lang.IO`** (final) |
| `--enable-preview` for compact files | **Not needed** on JDK 25+ |

For code targeting **stable Java 21/23**, the broader compatibility option remains `System.out.println(...)` and appropriate `BufferedReader`/`Scanner`. **`java.lang.IO` only exists from Java 25 onward**, and cannot be called in source compiled with `--release 21` or `--release 23`.

### A Small Interactive Example

File `Greet.java` on JDK 25+:

~~~java
void main() {
    String name = IO.readln("Your name: ");
    if (name == null || name.isBlank()) {
        IO.println("Hello, guest!");
        return;
    }
    IO.println("Hello, " + name.strip() + "!");
}
~~~

`readln(String)` reads from `System.in`, returning **`null` on EOF**. Do not assume the terminal is always interactive (CI or containers may have no input). **Do not use `readln` to collect secrets** and print them to logs; if the application needs passwords, use an API/mechanism suited to the environment and threat model.

Specifically, the `java.lang.IO` Javadoc warns: **after calling `readln` for the first time, mixing further reads from `System.in` using other APIs has unspecified behavior**. Choose **one consistent way to read stdin** in each program rather than arbitrarily interleaving `Scanner`/`BufferedReader`/`IO.readln`.

## 7. Automatic Import from `java.base`: Convenient When Small, Must Understand When Converting

In a final compact source file, Java automatically imports on demand **public top-level classes/interfaces belonging to packages exported by the `java.base` module**. In terms of name scope, it is equivalent to having:

~~~java
import module java.base;
~~~

at the top of the compact file.

For example, you can use these names **without writing imports manually**:

| Simple Name | Package | Why Available in a Compact File? |
|---|---|---|
| `List` | `java.util` | Exported by `java.base` |
| `Map` | `java.util` | Exported by `java.base` |
| `Stream` | `java.util.stream` | Exported by `java.base` |
| `Collectors` | `java.util.stream` | Exported by `java.base` |
| `Function` | `java.util.function` | Exported by `java.base` |
| `Path` | `java.nio.file` | Exported by `java.base` |
| `Duration` | `java.time` | Exported by `java.base` |

`java.lang` remains implicitly imported in **every** Java compilation unit; do not confuse that general mechanism with the **automatic module import specific to compact source files**.

### Illustrating Without Imports

~~~java
void main() {
    List<String> items = List.of("a", "b", "a");

    Map<String, Long> counts = items.stream()
            .collect(Collectors.groupingBy(
                    Function.identity(),
                    Collectors.counting()));

    IO.println(counts);
}
~~~

In a named class, `List`/`Map`/`Collectors`/`Function` **do not appear automatically** just because the class is on the same JDK. Specific imports or `import module java.base;` (final in JDK 25, JEP 511) are required.

### Why Add Explicit Imports When Moving to a Named Class?

- Reduces ambiguous names when multiple packages/modules have public types sharing a simple name.
- Makes source dependencies easy to read during code review.
- Enables code to target **stable Java 21/23** if the remaining APIs permit.
- Avoids relying on automatic module import, which only applies to compact source files.

**Do not misunderstand automatic imports as loading all JDK classes at runtime.** `import` is solely a **name resolution rule during compilation**; it does not instantiate all objects or run static initializers.

## 8. End-to-End Problem: Eligible Scores Report

We build a small tool that takes **a minimum score threshold** from the command line and filters sample data:

~~~text
scores = [12, 18, 20]

No threshold passed:
  eligible=[12, 18, 20]
  total=50

Passing threshold=18:
  eligible=[18, 20]
  total=38

Passing threshold=21:
  eligible=[]
  total=0
~~~

A small tool suits a compact source file. However, when requirements arise for **packaging, unit testing helper methods, and reusing within another application**, we move **the same logic** into a named class.

~~~mermaid
flowchart TD
    A["Stage A: CompactScores.java<br/>implicit class, instance main"] --> B["Stage B: CompactScores.java<br/>explicit named class, instance main"]
    B --> C["Stage C: demo.scores.ScoreReport<br/>named package + static main"]
    C --> D["Stage D: ScoreReportTest<br/>dedicated API, smoke test"]
    D --> E["Stage E: executable JAR<br/>build + test"]
    A --> F["Focus on single file and algorithm"]
    B --> G["Type name, imports, access modifiers"]
    C --> H["Stable Java 21/23 compatibility"]
    D --> I["Reusability and validation"]
    E --> J["Controlled release"]
~~~

**Conversion goal:** With threshold 18, every stage produces **`eligible=[18, 20]`** and **`total=38`**. Each step adds code organization structure **without changing business logic**.

## 9. Stage A: Complete Compact Program on JDK 25+

Create **`CompactScores.java`**:

~~~java
// Java 25+ final compact source file.
// No package, import, class, or static main.

List<Integer> scores = List.of(12, 18, 20);

List<Integer> eligible(int minimum) {
    return scores.stream()
            .filter(score -> score >= minimum)
            .toList();
}

void main(String[] args) {
    if (args.length > 1) {
        throw new IllegalArgumentException(
                "Usage: java CompactScores.java [minimum]");
    }

    int minimum = args.length == 0
            ? 0
            : Integer.parseInt(args[0]);

    List<Integer> selected = eligible(minimum);
    int total = selected.stream()
            .mapToInt(Integer::intValue)
            .sum();

    IO.println("eligible=" + selected);
    IO.println("total=" + total);
}
~~~

**This is a complete Java file:** the compiler creates an implicit class wrapping the members. The variable `scores` is an **instance field**, `eligible` is an **instance method**, and `main` is an **instance method**.

### Running Directly from Source

~~~shell
java --version
javac --version

# JDK 25+:
java CompactScores.java
java CompactScores.java 18
java CompactScores.java 21
~~~

Expected three runs:

~~~text
eligible=[12, 18, 20]
total=50
~~~

~~~text
eligible=[18, 20]
total=38
~~~

~~~text
eligible=[]
total=0
~~~

**No `--enable-preview` needed**. `List` is automatically imported via `java.base` in compact source; `IO` comes from `java.lang` (JDK 25+).

### Passing Invalid Input

~~~shell
java CompactScores.java wrong
java CompactScores.java 1 2
~~~

Expected: the program **returns nonzero** due to `NumberFormatException` or `IllegalArgumentException`. When turning this into a production CLI, add exit-code conventions and usage instructions rather than relying solely on stack traces.

### Compiling to a Class and Running

~~~shell
javac --release 25 -encoding UTF-8 CompactScores.java
java CompactScores 18
~~~

Per Oracle JDK 25 guidance, the compiler/launcher **may name the class file after the basename** `CompactScores`, and `java CompactScores` runs as shown. However, that **does not mean** other source code can write `new CompactScores()` to instantiate the implicit class: **that name is not allowed to be referenced directly in Java source**.

For a one-off practice file, `java CompactScores.java` is more concise. When needing a stable artifact, packages, and public APIs, move to an explicit class.

## 10. Stage B: Wrapping Methods/Fields in a Named Class

Keep the same **filename `CompactScores.java`**, but replace its contents with:

~~~java
import java.util.List;

public final class CompactScores {
    private final List<Integer> scores = List.of(12, 18, 20);

    private List<Integer> eligible(int minimum) {
        return scores.stream()
                .filter(score -> score >= minimum)
                .toList();
    }

    // Instance main is officially supported starting in JDK 25.
    void main(String[] args) {
        if (args.length > 1) {
            throw new IllegalArgumentException(
                    "Usage: java CompactScores [minimum]");
        }

        int minimum = args.length == 0
                ? 0
                : Integer.parseInt(args[0]);

        List<Integer> selected = eligible(minimum);
        int total = selected.stream()
                .mapToInt(Integer::intValue)
                .sum();

        IO.println("eligible=" + selected);
        IO.println("total=" + total);
    }
}
~~~

### Changes Compared to Stage A

| Before: Compact File | After: Named Class |
|---|---|
| No `class` in source | `public final class CompactScores` |
| Compiler auto-generates implicit class | Type explicitly declared, **named** |
| `List` auto-imported via `java.base` | **`import java.util.List;`** added |
| `scores` is an instance field with default access | `private final`, clear encapsulation |
| `eligible` package-private | `private` (or other API access if tests/reuse need it) |
| Instance `void main(String[] args)` | **Retained** as-is on JDK 25+ |
| `IO.println` | **Retained** since `IO` is in `java.lang` in JDK 25+ |
| Cannot reference implicit class by name | Can call `new CompactScores()` if constructor is accessible |

**This is the upgrade path with minimal code changes on JDK 25–27.** There is no need to force all methods to be `static` when converting a source file into an explicit class, because **instance main is already a final feature**.

### Running and Verifying Output

~~~shell
javac --release 25 -encoding UTF-8 CompactScores.java
java CompactScores 18
~~~

Expected:

~~~text
eligible=[18, 20]
total=38
~~~

### Error If Forgetting `import java.util.List`

If you only write:

~~~java
public final class CompactScores {
    List<Integer> scores = List.of(12, 18, 20);
}
~~~

the compiler will report **cannot find symbol: List** in a regular named source file, because **automatic import of the entire `java.base` module is exclusive to compact source files**, not all Java files. Named classes still receive `java.lang.*` by default, but **do not receive `java.util.*`** by default.

The fix is `import java.util.List;` or the FQN `java.util.List`. When code spans many related packages, `import module java.base;` can be used on JDK 25+, though **explicit imports** are usually easier to review and also work for stable Java 21/23.

## 11. When Is Moving Only to a Named Class Enough?

Stage B makes sense when:

- There are a few helper methods and fields that should be made private.
- You want to instantiate objects, extract interfaces/reusable classes, and test logic.
- Deploying solely on **JDK 25 or later**, without an older runtime floor.
- Named packages or multiple modules are not yet needed.

However, if the code must run on **Java 21/23 without preview**, **instance main** and `java.lang.IO` lack equivalent stable contracts on those releases. Proceed to **Stage C** with `public static void main(String[] args)` and `System.out.println(...)`, and select the matching compiler `--release`.

### Must Distinguish “Class Name” From “Package”

Having `public class CompactScores` **does not automatically create a named package**. Without `package ...;`, the class remains in the **unnamed package**. It now has a name that Java source can reference within allowed scope, but code in **named packages** cannot import a type from the unnamed package as a normal library API.

When a project needs layering, tests in packages, module descriptors, or build tools, move to:

~~~java
package demo.scores;

public final class ScoreReport {
    // ...
}
~~~

and place the file at the exact path `src/main/java/demo/scores/ScoreReport.java`.

## 12. Stage C: Named Class, Named Package, and Java 21/23-Compatible Main

When turning a program from a learning exercise into an integrable component, it should have an **explicit package**, a **testable API**, and an **entry point that does not depend on JDK 23 preview**.

Directory tree:

~~~text
score-report/
├── src/
│   ├── main/
│   │   └── java/
│   │       └── demo/
│   │           └── scores/
│   │               └── ScoreReport.java
│   └── test/
│       └── java/
│           └── demo/
│               └── scores/
│                   └── ScoreReportTest.java
└── build/                          # Created during build, do not commit
    ├── classes/
    │   ├── main/
    │   └── test/
    └── score-report.jar
~~~

### File `src/main/java/demo/scores/ScoreReport.java`

~~~java
package demo.scores;

import java.util.List;

/** Generates a score report from a fixed dataset. */
public final class ScoreReport {

    private final List<Integer> scores;

    public ScoreReport(List<Integer> scores) {
        this.scores = List.copyOf(scores);
    }

    /** Scores not less than the given threshold. */
    public List<Integer> eligible(int minimum) {
        return scores.stream()
                .filter(score -> score >= minimum)
                .toList();
    }

    /** Sum of scores meeting the threshold. */
    public int total(int minimum) {
        return eligible(minimum).stream()
                .mapToInt(Integer::intValue)
                .sum();
    }

    /** Stable entry point since Java versions prior to JDK 21. */
    public static void main(String[] args) {
        if (args.length > 1) {
            throw new IllegalArgumentException(
                    "Usage: ScoreReport [minimum]");
        }

        int minimum = args.length == 0
                ? 0
                : Integer.parseInt(args[0]);

        ScoreReport report =
                new ScoreReport(List.of(12, 18, 20));

        System.out.println("eligible=" + report.eligible(minimum));
        System.out.println("total=" + report.total(minimum));
    }
}
~~~

### Intentional Changes

1. **`package demo.scores;`**: creates a namespace importable from other packages; file placed in matching directory tree.
2. **`import java.util.List;`**: no longer relies on automatic import meant for compact files.
3. **`public final class ScoreReport`**: type has a canonical name, referenceable from other Java sources.
4. **Constructor taking `List<Integer>`**: no longer hard-codes all data in an instance field initializer; allows tests to pass different fixtures.
5. **`List.copyOf(scores)`**: prevents external code from mutating the source list after passing it; note this is a shallow snapshot and rejects `null` elements.
6. **`eligible` and `total` are instance methods**: business logic can be used/reused without running the CLI.
7. **`public static void main(String[] args)`**: compatible with **stable JDK 21/23** launchers without needing instance-main preview.
8. **`System.out.println(...)`**: present on JDK 21/23, avoiding `java.lang.IO` which only exists from JDK 25.
9. **`String[] args`**: receives command-line input under the standard contract, easy to integrate with build tools.
10. **`final` class**: prevents unintended inheritance in the example; real applications only keep `final` if the design does not require extension.

### Compiling and Running at Java 21 Compatibility Floor

From the `score-report/` root directory:

~~~shell
java --version
javac --version

mkdir -p build/classes/main build/classes/test

javac --release 21 -encoding UTF-8 \
  -d build/classes/main \
  src/main/java/demo/scores/ScoreReport.java

java -cp build/classes/main demo.scores.ScoreReport 18
~~~

The commands above use **Bash** line continuation; on **PowerShell** (creating directories before compiling):

~~~powershell
New-Item -ItemType Directory -Force -Path "build/classes/main","build/classes/test" | Out-Null
javac --release 21 -encoding UTF-8 -d build/classes/main src/main/java/demo/scores/ScoreReport.java
java -cp build/classes/main demo.scores.ScoreReport 18
~~~

**Preparing output:** `javac -d` can create subdirectories for packages once the output root exists; hence the commands above proactively create `build/classes/main` and `build/classes/test` so they work immediately on a fresh workspace.

Result:

~~~text
eligible=[18, 20]
total=38
~~~

**Why `--release 21`?** The code uses APIs already stable in Java 21, so there is no need to force the runtime environment up to Java 25. If the product contract is **Java 23 minimum**, `--release 23` can be used with the exact same code. `--release` locks syntax, classfile target, and platform APIs; it **does not install or run the target release's JVM**.

## 13. Stage D: Standalone Smoke Test Without JUnit

Create **`src/test/java/demo/scores/ScoreReportTest.java`**:

~~~java
package demo.scores;

import java.util.List;

public final class ScoreReportTest {

    private static void checkEquals(
            Object expected, Object actual, String caseName) {
        if (!expected.equals(actual)) {
            throw new AssertionError(
                    caseName + ": expected=" + expected
                            + ", actual=" + actual);
        }
    }

    public static void main(String[] args) {
        ScoreReport report =
                new ScoreReport(List.of(12, 18, 20));

        checkEquals(
                List.of(12, 18, 20),
                report.eligible(0),
                "no threshold");

        checkEquals(
                List.of(18, 20),
                report.eligible(18),
                "threshold 18");

        checkEquals(38, report.total(18), "total 18");

        checkEquals(
                List.of(),
                report.eligible(21),
                "threshold 21");

        checkEquals(0, report.total(21), "empty total");

        System.out.println("ALL TESTS PASSED");
    }
}
~~~

Compile and run:

~~~shell
# After building main:
javac --release 21 -encoding UTF-8 \
  -cp build/classes/main \
  -d build/classes/test \
  src/test/java/demo/scores/ScoreReportTest.java

java -cp "build/classes/test:build/classes/main" \
  demo.scores.ScoreReportTest
~~~

On Windows PowerShell, the classpath separator is **`;`**:

~~~powershell
javac --release 21 -encoding UTF-8 -cp build/classes/main -d build/classes/test src/test/java/demo/scores/ScoreReportTest.java
java -cp "build/classes/test;build/classes/main" demo.scores.ScoreReportTest
~~~

Expected output:

~~~text
ALL TESTS PASSED
~~~

### Why Is Stage D Better Than Just Running `main`?

- Tests pass **the same sample data** while checking different thresholds without spinning up multiple CLI JVMs.
- Directly tests **business logic** (`eligible`, `total`) without parsing stdout.
- Covers the **empty result** case, verifying when no elements meet the threshold.
- `checkEquals` throws `AssertionError` explicitly, avoiding being disabled since Java `assert` is off by default (`-ea` is needed to enable `assert`).
- Does not depend on network, stdin, system clock, or thread scheduling: results are **deterministic**.

**Limitation:** This is an educational smoke test, not a replacement for a production JUnit/CI integration suite. If production handles out-of-range scores, null data, `int` overflow, or large user datasets, corresponding validation and tests must be added.

## 14. Stage E: Packaging an Executable JAR With a Named Class

After compiling Stage C, you can package the artifact:

~~~shell
# Bash or PowerShell, when build/ directory exists:
jar --create --file build/score-report.jar \
  --main-class demo.scores.ScoreReport \
  -C build/classes/main .
~~~

PowerShell one-liner:

~~~powershell
jar --create --file build/score-report.jar --main-class demo.scores.ScoreReport -C build/classes/main .
~~~

Verify:

~~~shell
jar --list --file build/score-report.jar
java -jar build/score-report.jar 18
~~~

The JAR should contain:

~~~text
META-INF/MANIFEST.MF
demo/scores/ScoreReport.class
~~~

And **need not** contain `demo/scores/ScoreReportTest.class`. Using `-C build/classes/main .`, test classes reside in a separate output directory so they do not leak into the artifact.

JAR execution output:

~~~text
eligible=[18, 20]
total=38
~~~

**Do not assume `javac` automatically builds an executable JAR**: `javac` emits classfiles, while `jar --create --main-class` builds the archive/manifest. If integrating multiple dependencies or generated sources, choose Maven/Gradle with clear packaging/reproducibility.

### Can You Package a JAR Directly From Compact Source?

Compact source is still Java source and the compiler can emit a class file, but **the implicit class name cannot be referenced in Java source in the usual way**. If the goal is publishing a reusable library or official API, **convert to an explicit named class** first, rather than relying on an implementation-chosen implicit class name for long-term artifact design.

## 15. Source-File Mode, `javac`, and Java Launcher Differ

| Execution Method | Example | Characteristics |
|---|---|---|
| **Source-file launch** | `java CompactScores.java 18` | Launcher compiles source and runs directly |
| **Explicit compilation** | `javac --release 25 CompactScores.java` | Generates class file for subsequent execution |
| **Class launch** | `java CompactScores 18` | Uses previously compiled class |
| **Named package class launch** | `java -cp build/classes/main demo.scores.ScoreReport 18` | Classpath + canonical name |
| **Executable JAR** | `java -jar build/score-report.jar 18` | Artifact with manifest/entry point |

### Do Not Conflate File Extensions With API Contracts

With `java File.java`, the Java launcher receives **a source file** and enters source-file mode. With `java demo.scores.ScoreReport`, the launcher receives a **fully qualified class name** and looks up the class on the classpath/module path.

In modern JDKs, source-file mode has continued to improve (including **multi-file source-code programs**). However, that **does not automatically replace** packaging and dependency management workflows: applications with lifecycles/deployments require reproducible builds.

### A Compact File Is Not an “Interpreted Script”

`java CompactScores.java` still uses the **Java compiler** inside the launcher workflow; it does not compile line-by-line like an interpreter. Type-checking errors remain compile errors, such as calling a nonexistent method or assigning a mismatched type.

**Do not infer from the lack of a class declaration that the JVM has top-level functions**: methods/fields actually reside in an **implicitly declared class**.

## 16. Limitations of Compact Source Files in Large Designs

| Requirement | Compact Source File | Explicit Named Class |
|---|---|---|
| Small one-off program | Very suitable | Also works, more ceremony |
| A few instance fields/helper methods | Yes | Yes |
| Reuse type from another named package | **Not suitable**; implicit class has no usable canonical source name | Suitable |
| Place source in a named package | Not the compact structure | Yes with `package ...;` |
| Declare public API | Not the goal | Yes |
| Parameterized constructor | Implicit class cannot declare custom constructors | Yes |
| Interface inheritance/custom extends | Does not apply to implicit class | Yes |
| `module-info.java` and JPMS public boundary | Not the goal | Yes |
| Unit tests instantiating objects directly | Cannot `new` implicit class by Java source name | Yes |
| CLI with multiple commands, layers, dependencies | Consider migrating | Easier to organize |
| Java 21/23 runtime without preview | **Do not use Java 25 final compact form** | Classic main suitable |

### Why Not “Simulate” the Implicit Class Name?

The JDK 25 compiler may name the implicit class based on the source file's basename, but **that is a host/tooling choice**. Java source itself has no declaration for that name, so it cannot serve as a `public API` contract.

Once you start wanting to:

- write `new CompactScores()` from other source;
- declare parameterized constructors;
- apply interfaces to the type;
- import from another named package;
- mock/test methods by imported type;
- use `ServiceLoader` or a modularized architecture;

then **migrate to a named class** instead of finding workarounds relying on implementation details.

## 17. “Incremental Expansion” Mindset: Each Requirement Leads to New Structure

~~~mermaid
flowchart TD
    A["Small problem with one main statement"] --> B{"Need helpers/fields?"}
    B -->|"Yes"| C["Add instance methods/fields<br/>to compact file"]
    B -->|"No"| D["Keep compact file"]
    C --> E{"Need named type for reuse/testing?"}
    E -->|"Not yet"| D
    E -->|"Yes"| F["Wrap in explicit named class<br/>add missing imports"]
    F --> G{"Need stable JDK < 25?"}
    G -->|"Yes"| H["public static main + compatible API<br/>--release per runtime floor"]
    G -->|"No"| I["Can keep instance main"]
    H --> J["Extract package/service/tests/JAR"]
    I --> J
    J --> K["CI, compatibility, dependencies"]
~~~

### Observable “Transition Triggers”

| When This Need Appears | Action |
|---|---|
| Need dynamic data instead of hard-coding | Create methods/constructors accepting input |
| Calculations must be callable from tests | Separate calculation from `main` |
| Multiple Java files exist | Assign packages, use appropriate build tool |
| Multiple developers collaborate | Named classes/APIs, README, tests |
| Must run on Java 21/23 | Do not use source syntax/APIs only finalized in Java 25 |
| Need binary releases | Build classfiles/JARs, test runtime floor |
| Involves secrets, file uploads, large I/O | Add validation, resource limits, access controls |
| Need logging/metrics/retries | Separate presentation from business logic, test independently |

The “small → large” journey is not merely adding `class { ... }` braces. A clean transition also clarifies **namespaces, API contracts, input data, runtime compatibility, and testability**.

## 18. Typical Migration Errors

### 18.1. Forgetting Imports When Leaving Compact Syntax

~~~java
public class Broken {
    List<String> names = List.of("a", "b");
}
~~~

The compiler may report `cannot find symbol: List`. Because the file is now a **regular compilation unit**, it no longer auto-imports all exported packages from `java.base`. Fix with:

~~~java
import java.util.List;

public class Fixed {
    List<String> names = List.of("a", "b");
}
~~~

These are **two separate files** if using two public classes; do not paste both into the same `.java` file.

### 18.2. Using `IO.println` on a Java 21/23 Target

~~~java
public class BrokenOldTarget {
    public static void main(String[] args) {
        IO.println("Hello"); // java.lang.IO only exists starting in 25
    }
}
~~~

If compiling with `--release 21` or `--release 23`, the compiler must reject it: `java.lang.IO` does not exist in that target. Use:

~~~java
public class FixedOldTarget {
    public static void main(String[] args) {
        System.out.println("Hello");
    }
}
~~~

**Do not “fix” by removing `--release` and letting the JDK 27 compiler compile Java 27 APIs against an old target:** you must use the lowest API level actually supported by the target runtime.

### 18.3. Keeping Unqualified `println` From Preview

~~~java
void main() {
    println("Hello"); // Java 25 final: does not auto static-import IO.println
}
~~~

Fix:

~~~java
void main() {
    IO.println("Hello");
}
~~~

Or explicitly static-import from **`java.lang.IO`**, though for learner examples `IO.println` is clearer.

### 18.4. Forgetting to Switch to Static `main` When Target Is Below 25

~~~java
// Instance main was finalized in Java 25,
// but is not a stable entry point on Java 21/23:
public class BrokenCompatibility {
    void main() {
        System.out.println("Demo");
    }
}
~~~

Solution for stable Java 21/23 support:

~~~java
public class StableCompatibility {
    public static void main(String[] args) {
        System.out.println("Demo");
    }
}
~~~

**Regarding compile vs launch:** A `void main()` method in Java 21 may be accepted by the compiler as an ordinary method in an explicit class, but the **Java 21 launcher will not select it as an entry point**. This is a **launch protocol** issue, not necessarily method syntax.

### 18.5. Adding a `package` Statement to a Compact File

You cannot simultaneously keep a file with methods outside any explicit class and treat it as a class in a normal **named package**. When needing `package demo.scores;`, **place methods/fields inside a named class**, just like Stage C.

### 18.6. Trying to Use `new` With an Implicit Class

~~~java
// There is no source-level type declaration "CompactScores"
// simply because the compact file is named CompactScores.java:
CompactScores report = new CompactScores();
~~~

Even if `CompactScores.class` is visible after compilation, an implicit class **cannot be referenced by name in Java source**. Convert to an explicit named class to obtain constructors/APIs.

## 19. Specific Tests for Versions and the Launch Protocol

### 19.1. Passing Cases

| Source | Compiler / Runtime | Expected |
|---|---|---|
| `CompactScores.java` (compact) | JDK 25, `java CompactScores.java 18` | `eligible=[18, 20]`, `total=38` |
| `CompactScores.java` (compact) | JDK 27, source-file mode | Same result |
| `CompactScores.java` (explicit named + instance main) | JDK 25+ | Compiles/runs without preview |
| `ScoreReport.java` (named + static main) | JDK 25/27 compiler, `--release 21` | Compiles successfully |
| `ScoreReportTest.java` | Suitable Java 21+ runtime | `ALL TESTS PASSED` |
| `score-report.jar` | Suitable Java 21+ runtime | Runs if dependencies are compatible |

### 19.2. Expected Failure Cases

| Source / Command | Expected | Explanation |
|---|---|---|
| Compact source `--release 21` without preview | Compiler rejects | Final syntax only from Java 25 |
| Compact source `--release 23` without preview | Compiler rejects | Java 23 was only preview JEP 477 |
| Named file using `IO.println` with `--release 21` | Compile fail | `java.lang.IO` is from 25 |
| Explicit class file missing `import List` | Compile fail | No longer has automatic `java.base` import |
| `java CompactScores.java abc` | Runtime nonzero | Invalid integer input |
| `java CompactScores.java 1 2` | Runtime nonzero | Too many arguments |
| `private void main()` as sole entry point | Launch fail | Private is not a launch candidate |
| `int main()` as sole entry point | Launch fail | Candidate must return void |
| JDK 21 launcher with only instance `void main()` | Launch fail | This entry point was not final in 21 |
| Target-25 class file run on Java 21 | `UnsupportedClassVersionError` | Classfile major version too new |
| JDK 23 preview classfile run on JDK 25 | Should not expect it to run | Preview binary is tied to its release |
| Source has `package` yet methods outside class | Syntax error | Not a valid compact compilation unit |

**Negative tests must not merely check for a “nonzero exit code”** and pass: confirm the **expected error cause**, otherwise missing JDKs or wrong file paths could be misinterpreted as passing tests.

### 19.3. Class-File Major Versions

When the compiler generates a classfile for a target:

| Java Target | Class-File Major |
|---|---:|
| Java 21 | 65 |
| Java 23 | 67 |
| Java 24 | 68 |
| **Java 25** | **69** |
| Java 27 | 71 |

Inspect:

~~~shell
javap -verbose build/classes/main/demo/scores/ScoreReport.class
~~~

For Stage C using `--release 21`, expect **`major version: 65`**. The classfile target is a **necessary condition** for runtime compatibility, not proof that all dependencies or reflection are compatible.

## 20. Difference Between Source Compatibility and Runtime Compatibility

Some people mistakenly assume that if source runs with `java File.java` on JDK 27, it can definitely build a JAR running on JDK 21. In reality there are **three separate layers**:

1. **Syntax/language:** Does the compiler recognize `compact source file`, `instance main`, and other syntax?
2. **Platform APIs:** Do the methods/classes referenced by the source already exist on the lowest target runtime?
3. **Runtime/packaging:** Do class-file major version, dependencies, module path, native libraries, and launcher entry point work in the deployment environment?

| Practice | Semantics |
|---|---|
| `javac --release 25 CompactScores.java` | Permitted to use final compact + `java.lang.IO`, creates target-25 classfile |
| `javac --release 21 ScoreReport.java` | Uses syntax/APIs up to Java 21, target-21 classfile |
| `javac --source 21 --target 21 ...` on JDK 27 compiler | **Does not** lock Java platform APIs to 21 like `--release` |
| `java CompactScores.java` on JDK 27 | Runs source with current compiler/runtime, **does not** automatically guarantee Java 21 compatibility |
| `java -jar score-report.jar` on JDK 21 | Tests real artifact, also depends on APIs and dependencies |

**Choose the target based on the minimum runtime that must be supported**, not the JDK installed on your laptop or the version in a lesson. If an app only needs JDK 25 LTS, you **can** keep instance main/`IO` from Stage B; if Java 21 is mandatory, Stage C is the stable choice.

## 21. Organizing Projects With Multiple Files and Resources

When a compact program starts needing CSVs, configuration, or HTTP APIs, do not cram everything into a huge `main` method. Reference structure:

~~~text
my-service/
├── src/main/java/demo/scores/
│   ├── ScoreReport.java       # entry point
│   ├── ScoreService.java      # business logic
│   ├── ScoreRepository.java   # data reading
│   └── Score.java             # record/model
├── src/main/resources/
│   └── data/example-scores.csv
├── src/test/java/demo/scores/
│   └── ScoreServiceTest.java
└── build/
~~~

This is an **architectural suggestion**, not files created in the earlier runnable examples. When using a build tool:

- Main sources and test sources are compiled by separate tasks.
- Main resources go into the application classpath/JAR; test fixtures go only into the test classpath.
- Data changing at runtime should live in an **external file/database**, not be written back into resources inside a JAR.
- APIs meant to be imported from other packages must belong to a **named class**, not an implicit class from a compact source.
- If using JPMS, sources must have a valid `module-info.java` with properly designed module exports/requires.
- Do not commit secrets/API keys or personal data into `src/main/resources`.

Compact source files are useful when **starting** an idea; explicit classes/modules are useful for **reuse, testing, and long-term maintenance**.

## 22. Maven/Gradle Integration According to Runtime Floor

### Maven: Configuring the Release API

Example fragment in `pom.xml` when Stage C must support Java 21:

~~~xml
<properties>
    <maven.compiler.release>21</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
~~~

This is not a complete POM. The Maven Compiler Plugin can map the value to `javac --release`, but the actual JDK running Maven/Compiler Plugin must be verified in toolchains/build logs.

If the source still uses a **compact file** or `java.lang.IO`, `--release 21` is **incompatible**: either raise the runtime floor to 25 or switch the code to Stage C.

### Gradle Kotlin DSL: Distinguishing Compiler JDK and Release Target

~~~kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(25))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(21)
    options.encoding = "UTF-8"
}
~~~

- **Compiler**: JDK 25.
- **Target**: Java 21 language/classfile/API.
- **Runtime tests**: must be configured and verified separately; the compiler toolchain **does not automatically ensure** integration tests run on the lowest JVM.
- For products running only on JDK 25+, `options.release.set(25)` can be set after officially dropping legacy runtime support.

**Do not assume Maven/Gradle automatically converts a compact source file into a regular class**. The build tool passes the source to javac according to the compiler release; you must use syntax appropriate for the target version.

## 23. CI Workflow: Do Not Confuse “Works on My Machine” With a Portable Artifact

~~~mermaid
flowchart TD
    A["Determine minimum runtime"] --> B["Select supported javac JDK"]
    B --> C["Compile with --release per floor"]
    C --> D{"Compile succeeded?"}
    D -->|"No"| E["Fix syntax/API<br/>or intentionally raise minimum runtime"]
    D -->|"Yes"| F["Unit/smoke tests"]
    F --> G["Package artifact"]
    G --> H["java -jar on lowest runtime"]
    H --> I{"Passed?"}
    I -->|"No"| J["Fix dependencies, classfile, module, launch"]
    I -->|"Yes"| K["Test further on current deployment JDK"]
    K --> L["Publish if passing"]
~~~

### Suggested Quality Gates

| Gate | What Is Checked? |
|---|---|
| **Version check** | `java --version`, `javac --version`, and supported `--release` |
| **Compile** | Source matches language/API target |
| **Logic test** | `ScoreReportTest` asserts exact outputs |
| **CLI smoke** | With threshold 18, exact output |
| **Negative tests** | Invalid/malformed inputs are not ignored |
| **Artifact** | JAR contains only production classes, manifest Main-Class |
| **Runtime floor** | Run JAR on the lowest committed JDK |
| **Current JDK** | Regression test on the deployed JDK |
| **Preview audit** | Do not ship binaries depending on JDK 23/24 previews |
| **Security** | Do not log secrets, do not fetch uncontrolled external files/URLs |

### Simple Bash Smoke Test for Stage C

~~~bash
#!/usr/bin/env bash
set -euo pipefail

javac --release 21 -encoding UTF-8 \
  -d build/classes/main \
  src/main/java/demo/scores/ScoreReport.java

javac --release 21 -encoding UTF-8 \
  -cp build/classes/main \
  -d build/classes/test \
  src/test/java/demo/scores/ScoreReportTest.java

java -cp "build/classes/test:build/classes/main" \
  demo.scores.ScoreReportTest

java -cp build/classes/main demo.scores.ScoreReport 18
~~~

This is a **smoke script** without automated stdout comparison; it stops when the compiler/test returns nonzero and prints output for inspection. In production CI, add assertions on CLI stdout/exit codes, inspect JAR contents, and run across a runtime matrix.

PowerShell equivalents should inspect `$LASTEXITCODE` after each external command, especially when negative tests are commands **intended to fail**; do not rely on `$?` or only visually checking output lines.

## 24. Common Confusions

| Confusion | Accurate Explanation |
|---|---|
| “Compact file is an uncompiled script” | The launcher still uses the compiler/source-file mode |
| “Java 23 already finalized compact source files” | **False**: JDK 23 was **third preview JEP 477**, finalized in **JDK 25 JEP 512** |
| “Enable `--enable-preview` on JDK 27 to run preview 23” | No: preview is bound to its own compiler/runtime release |
| “`println(...)` is automatically available in JDK 25 compact files” | No: use **`IO.println(...)`** or explicit static import |
| “`java.io.IO` is still the final API” | No: the final API is **`java.lang.IO`** |
| “`IO.println` works with `--release 21`” | No: `java.lang.IO` was added in JDK 25 |
| “`List` is always auto-imported in every Java file” | No: broad automatic import from `java.base` is for compact compilation units |
| “The filename is a class name you can `new` from source” | No: the name of an **implicit class** cannot be referenced as a source-level type |
| “Instance main only exists in compact files” | No: starting in JDK 25, explicit named classes can also have instance main |
| “`void main()` is a stable entry point on JDK 21” | No: traditional launcher entry main must be `public static void main(String[])` |
| “Two main overloads cause an error” | No: `main(String[])` takes precedence, even when argv is empty |
| “Just wrap the code in a class and you're done” | You must handle imports, packages, access, constructors, tests, and runtime targets |
| “`--release` only controls bytecode” | It also constrains **language rules and Java platform APIs** |
| “Running `java MyFile.java` creates a JAR” | No: source-file launch is not packaging |
| “JDK 25 source runs on JDK 27 so it definitely runs on JDK 21” | No: check compile floor, runtime floor, and dependencies |
| “Having a `public class` means having a named package” | No: to have a named package you must write `package ...;` |
| “`readln` can be freely mixed with `Scanner(System.in)`” | `java.lang.IO` Javadoc warns of unspecified behavior after the first `readln` |
| “Compact source file is suitable for a public library” | No: implicit class cannot be referenced by name, not a public reusable API |

## 25. Checklist for Converting a Compact Program Into a Named Class

### When Starting With a Compact Source File

- [ ] Use JDK **25+** for final syntax; do not accidentally turn on Java 23/24 previews.
- [ ] `void main()` or `void main(String[] args)` is launchable.
- [ ] Call `IO.println`, do not rely on auto-imported `println` from old previews.
- [ ] Only use `java.lang.IO` when targeting JDK 25+; avoid confusing it with `java.io.IO`.
- [ ] If using `List`, `Path`, `Collectors` without imports, know that is the automatic module import specific to compact source.
- [ ] CLI input has validation and deterministic results.
- [ ] Use compact files for genuinely simple programs containing no secrets or sensitive data.

### When Converting to an Explicit Named Class

- [ ] Name the class to match the filename if it is a public class.
- [ ] Wrap fields/methods in the class; do not place code statements directly in the class body outside initializers.
- [ ] Add **explicit imports** for public types outside `java.lang`.
- [ ] Choose access modifiers of fields/methods matching the API to expose.
- [ ] Move hard-coded data to constructor/method parameters when testing is needed.
- [ ] If minimum JDK is **25+**, instance main can be retained.
- [ ] If minimum JDK is **stable 21/23**, use classic `public static void main(String[])` and supported legacy APIs.
- [ ] Separate business logic from the CLI entry point and add unit tests.
- [ ] When needing a reusable component, assign a named package and proper source path.
- [ ] Compile with `--release` matching the lowest runtime actually supported.
- [ ] Test compiled classes/JARs on the minimum runtime and deployment JDK.
- [ ] Do not publish preview class files or rely on implicit class names as APIs.

### When the System Scales Up

- [ ] Choose appropriate Maven/Gradle toolchains and dependency versions.
- [ ] Separate main source, test source, resources, and build outputs.
- [ ] Use JPMS when module/access boundaries are required; do not force it into compact files.
- [ ] Control input and memory; do not load huge files into unbounded RAM.
- [ ] Add CI matrix, artifact provenance, code review, and quality gates.
- [ ] On newer JDKs, update to final APIs and test sources rather than retaining old preview syntax.

## 26. Hands-On Exercises

1. **Hello:** Write compact source file `Hello.java` on JDK 25+ using `void main()` and `IO.println`.
2. **Instance state:** Add field `int counter` and method `increase()`, observe result after two calls.
3. **Arguments:** Create `void main(String[] args)` printing the argument count.
4. **Overload:** Put both `main()` and `main(String[])` in the same file; explain which method the launcher selects when argv is empty.
5. **Automatic imports:** Use `List`, `Map`, `Collectors`, `Function` in a compact source file without imports; explain which module they come from.
6. **Thresholds:** Run `CompactScores.java` with 0, 18, 21 and verify each result.
7. **Invalid input:** Pass `abc` and two arguments; verify nonzero exit codes.
8. **Stage B:** Wrap all logic in `public final class CompactScores`.
9. **Import bug:** Deliberately remove `import java.util.List` in Stage B, observe the error, and fix it.
10. **Instance main:** Run an explicit class with `void main(String[] args)` on JDK 25+.
11. **I/O migration:** Fix a Java 23 preview example using `println` to `IO.println` on JDK 25+.
12. **Cross-version:** Explain why `java.lang.IO` is incompatible with `--release 23`.
13. **Stage C:** Create `demo.scores.ScoreReport` with `public static void main(String[])`.
14. **Constructor:** Turn `List.of(12,18,20)` into a constructor parameter protected by `List.copyOf`.
15. **Test:** Run `ScoreReportTest` and verify all 5 assertions pass.
16. **Boundary tests:** Add negative threshold, very large threshold, and empty input list cases.
17. **Package:** Explain why source in the unnamed package is not a public API importable freely from named packages.
18. **JAR:** Create `score-report.jar`, inspect its manifest, and run with argument 18.
19. **Release:** Compile Stage C with `--release 21` and use `javap -verbose` to verify major 65.
20. **Negative test:** Try compiling Stage B with `--release 21`; distinguish compiler language errors from the launcher protocol.
21. **Readline:** Write a compact file using `IO.readln`, handle EOF, and explain why not to mix other readers on `System.in`.
22. **Explain implicit class:** Why does the filename not become a source-level type allowed to be instantiated with `new`?
23. **Refactor:** Split `ScoreReport` into `ScoreService` and CLI entry point, keeping tests passing.
24. **Maven:** Use property `maven.compiler.release=21` for Stage C, verify the compiler JDK supports the target.
25. **Gradle:** Use JDK 25 toolchain and `options.release=21`, distinguishing compile target from test runtime.
26. **Preview migration:** Diagram the timeline JEP 445 → 463 → 477 → 495 → 512, noting the `java.io.IO` → `java.lang.IO` change.
27. **CI:** Design a pipeline compile → test → package → runtime matrix, avoiding treating any nonzero failure in negative tests as a pass.
28. **Decision:** For a 15-line script using only JDK 27, would you keep a compact source file? If it becomes a library usable on JDK 21, what needs to change?

**Completion criteria:** You can write a **final compact source file on JDK 25+** and migrate it into a named class **without changing behavior**, understand automatic `java.base` imports/`java.lang.IO`, pick instance or static main suited to the **minimum JDK**, and organize packages/tests/JARs for a growing project.

## 27. Official and Authoritative References

1. OpenJDK, [JEP 512: Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512) — **final JDK 25**; contract of compact files and entry points.
2. Oracle, [Compact Source Files and Instance Main Methods — JDK 25](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html) — full guide, examples, automatic imports, and “growing a program”.
3. Oracle, [Compact Source Files and Instance Main Methods — JDK 26](https://docs.oracle.com/en/java/javase/26/language/compact-source-files-instance-main-methods.html) — confirms guide remains applicable.
4. Oracle, [Java Language Changes by Release — JDK 27](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html) — confirms final in JDK 25 and `IO` changes.
5. Oracle, [`java.lang.IO` — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/IO.html) — standard API since 25, I/O, and `System.in` caveat.
6. Oracle, [Java Language Specification — JDK 25, 12.1.4](https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html#jls-12.1.4) — candidate main methods, priority order, instance launch.
7. Oracle, [`java` Tool — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — source-file mode and launcher procedure.
8. Oracle, [`javac` Tool — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html) — `--release` and compiling source.
9. Oracle, [`jar` Tool — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jar.html) — creating executable JARs with manifest.
10. OpenJDK, [JEP 477: Implicitly Declared Classes and Instance Main Methods (Third Preview)](https://openjdk.org/jeps/477) — **JDK 23 preview**, historical context.
11. Oracle, [Implicitly Declared Classes and Instance Main Methods — JDK 23](https://docs.oracle.com/en/java/javase/23/language/implicitly-declared-classes-and-instance-main-methods.html) — compares preview `java.io.IO` helper and implicit static imports.
12. OpenJDK, [JEP 495: Simple Source Files and Instance Main Methods (Fourth Preview)](https://openjdk.org/jeps/495) — JDK 24 preview.
13. OpenJDK, [JEP 445: Unnamed Classes and Instance Main Methods](https://openjdk.org/jeps/445) — initial JDK 21 preview.
14. OpenJDK, [JEP 463: Implicitly Declared Classes and Instance Main Methods (Second Preview)](https://openjdk.org/jeps/463) — JDK 22 preview.
15. OpenJDK, [JEP 511: Module Import Declarations](https://openjdk.org/jeps/511) — final JDK 25, helps explain `java.base` automatic imports in compact files.
16. OpenJDK, [JEP 467: Markdown Documentation Comments](https://openjdk.org/jeps/467) — another **final JDK 23** improvement, useful when writing Javadoc for named APIs.
17. Oracle, [Java Platform Modules — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/module-summary.html) — exported packages of `java.base`.

> **Takeaway:** A compact source file is **real Java with an implicit class**, very well suited for small problems. When needing a named type to instantiate objects, test, place in packages, and publish, **wrap members in an explicit named class**, add missing imports, and separate logic from `main`. With JDK 25–27 you can keep **instance main** and use **`java.lang.IO`**; to support stable Java 21/23, use **classic `public static main` + `System.out`** and an appropriate `--release`. Do not reapply automatic `println(...)` or `java.io.IO` syntax from Java 23/24 previews in current code.
