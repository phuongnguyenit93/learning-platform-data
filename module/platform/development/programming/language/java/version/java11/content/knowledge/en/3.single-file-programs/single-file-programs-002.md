# Organizing Classes, `main`, and Helpers in a Single Java File (Java 11+)

## Scope and Objectives

A small Java program can be written in **a single `.java` source file** while maintaining a clear structure: the main class handles startup, the `main` method coordinates the execution flow, and *helpers* perform small, clearly named operations. A single source file **does not mean** only a single class: a file can contain multiple methods, nested classes, and multiple *top-level classes* according to Java's rules.

This lesson uses standard **Java 11-compatible** syntax and continues to work on modern JDKs. Java 11 introduced direct execution of `.java` files with `java File.java`; that capability remains supported. Newer JDK releases have extended how source code can be launched, but these examples intentionally use `class` and `public static void main(String[] args)` so learners can compile and run on Java 11.

After this lesson, you can:

1. Choose the right placement for `main`, helper methods, helper classes, and imports.
2. Write a `.java` file containing one `public` class and non-`public` helper classes.
3. Distinguish `static` helper methods, top-level helper classes, and `static` nested helper classes.
4. Run using both `java File.java` and the `javac File.java` / `java MainClass` pair.
5. Avoid errors involving file names, access scope, calling `static` methods, and wrong class selection on launch.

## 1. Roles of File, Class, `main`, and Helpers

Visualize the responsibilities across three layers:

~~~text
ScoreReport.java              <- source file / compilation unit
├── public class ScoreReport  <- program entry point
│   └── main(String[] args)   <- reads input, calls logic, prints output
└── final class ScoreMath     <- top-level helper in the same file, not public
    ├── sum(...)
    ├── average(...)
    └── countAtLeast(...)
~~~

- **Source file:** typically structured with `package` (if used), then `import` statements, followed by top-level class/interface/type declarations. One `.java` file may declare multiple top-level types.
- **Main class:** named to describe the program's purpose, such as `ScoreReport`. Under traditional organization, this class is usually the only `public` class in the file.
- **`main`:** in Java 11 style, the standard entry point is `public static void main(String[] args)`; the JVM calls this method to start the program. `args` holds command-line arguments as `String` values.
- **Helper method:** a method that performs one small, well-defined task, such as `formatTitle` or `calculateTotal`. Helpers used only inside the class should prefer `private`.
- **Helper class:** a type grouping related methods or data. It can be placed at the **top level in the same file** or **nested inside the main class**.
- **`static`:** a member belonging to the class that can be called from `static main` without creating an object. A helper that requires per-object state should be an instance method called on an appropriate instance.

**Organization principle:** `main` should read like a clear sequence of steps; concrete calculations, conversions, validations, or formatting belong in helpers. Clear structure matters more than forcing multiple classes for a tiny task.

## 2. Simplest Pattern: One Class with a `private static` Helper Method

Create the file **`GreetingApp.java`**:

~~~java
public class GreetingApp {
    public static void main(String[] args) {
        String target = args.length == 0 ? "Java" : args[0];
        System.out.println(makeGreeting(target));
    }

    private static String makeGreeting(String target) {
        return "Hello, " + target + "!";
    }
}
~~~

Run directly on JDK 11 or later:

~~~bash
java GreetingApp.java Mai
~~~

**Stdout:**

~~~text
Hello, Mai!
~~~

Or compile and then run:

~~~bash
javac GreetingApp.java
java GreetingApp Mai
~~~

The stdout result is identical.

Key points:

- `GreetingApp` is the `public` class and the file name is `GreetingApp.java`.
- `main` is the entry point, taking `args[0]` if present; if no argument is passed, it uses `"Java"`.
- `makeGreeting` is `private` because only this class uses it; it is `static` so `main` can call it directly.
- `makeGreeting` returns a string instead of printing to the console itself, separating **data processing** from **output presentation**.
- `main` does not need `new GreetingApp()` because both `main` and the helper are `static`.
- For programs with only a few helpers tightly coupled to the main class, this is the easiest structure to maintain.

The code above is a complete program and needs no additional classes or libraries outside Java SE.

## 3. One File with Multiple Top-Level Classes: Main Class + Helper Class

When several helpers collaborate on one responsibility (such as score calculations), grouping them in a dedicated class keeps `main` concise and separates the control interface from processing logic. Still, only a single `.java` file is needed.

Create the file **`ScoreReport.java`** with **all** of the following code:

~~~java
import java.util.Locale;

public class ScoreReport {
    public static void main(String[] args) {
        // main receives arguments and coordinates, without containing statistical algorithms.
        int minimum = args.length == 0 ? 7 : Integer.parseInt(args[0]);
        int[] scores = {8, 10, 6};

        System.out.println("total=" + ScoreMath.sum(scores));
        System.out.printf(
                Locale.ROOT,
                "average=%.2f%n",
                ScoreMath.average(scores)
        );
        System.out.println(
                "atLeast" + minimum + "="
                        + ScoreMath.countAtLeast(scores, minimum)
        );
    }
}

// Second class in the same file: package-private, not declared public.
final class ScoreMath {
    private ScoreMath() {
        // Utility class does not need instantiation.
    }

    static int sum(int[] values) {
        int result = 0;
        for (int value : values) {
            result = Math.addExact(result, value);
        }
        return result;
    }

    static double average(int[] values) {
        if (values.length == 0) {
            throw new IllegalArgumentException(
                    "values must not be empty"
            );
        }
        return (double) sum(values) / values.length;
    }

    static int countAtLeast(int[] values, int minimum) {
        int count = 0;
        for (int value : values) {
            if (value >= minimum) {
                count++;
            }
        }
        return count;
    }
}
~~~

### First Way to Run: Java Source-File Mode

~~~bash
java ScoreReport.java
~~~

**Exact stdout** with default data:

~~~text
total=24
average=8.00
atLeast7=2
~~~

Try passing an argument to the program:

~~~bash
java ScoreReport.java 9
~~~

**Stdout:**

~~~text
total=24
average=8.00
atLeast9=1
~~~

### Second Way to Run: Explicit Compilation

~~~bash
javac ScoreReport.java
java ScoreReport
~~~

The output without arguments is the same three lines `total=24`, `average=8.00`, `atLeast7=2`. In this package-less example, `javac` normally produces two Java bytecode files: `ScoreReport.class` and `ScoreMath.class`. One source file containing **two classes** can produce **two `.class` files**.

To run the compiled version with an argument:

~~~bash
java ScoreReport 9
~~~

Both `java ScoreReport.java 9` and `java ScoreReport 9` pass the string `"9"` to `main`, but **how the program is selected and loaded differs**; see the comparison table in Section 5.

### Design Analysis

- **`ScoreReport`** contains `main` and output formatting. The main class is the sole `public` top-level class and is declared **before `ScoreMath`** to match the class selection rule in source-file mode.
- **`ScoreMath`** is the second top-level class; omitting `public` means *package-private* (accessible within the package only), not `private`. The `final` keyword simply prevents subclassing this class.
- **The `private ScoreMath()` constructor** prevents creating instances of the utility class from outside the class itself. Its processing methods are `static`, so they are called using the class name `ScoreMath.sum(...)`.
- `sum` uses `Math.addExact` so integer overflow is not silently ignored; `average` checks for an empty array before dividing; `countAtLeast` handles the input threshold. These helpers **do not print to the console**, enabling reuse and independent testing.
- `Locale.ROOT` in `printf` ensures the decimal separator is always a dot in the example regardless of the machine's locale.
- `Integer.parseInt(args[0])` converts a string to an integer. Non-numeric input throws `NumberFormatException`; real applications should validate argument count/format and report clear messages.
- `main` coordinates reading arguments, calling helpers, and displaying output; computational logic is encapsulated into methods whose names express their function.

**Why use a helper class instead of three helper methods right inside `ScoreReport`?** Because `ScoreMath` centralizes operations that can be reused independently of the CLI interface. If there is only a single small calculation used once, turning it into a new class can make the program unnecessarily verbose.

## 4. Another Option: `static` Nested Helper Class Inside the Main Class

Sometimes a helper serves only one program and should not appear as a top-level type visible to other classes in the same package. Use **`private static class`** or **`private static final class`** nested inside the main class.

Create the file **`NestedHelperDemo.java`**:

~~~java
import java.util.Locale;

public class NestedHelperDemo {
    public static void main(String[] args) {
        System.out.println(TextHelper.normalize("  JAVA  "));
    }

    private static final class TextHelper {
        private TextHelper() {
        }

        static String normalize(String value) {
            return value.strip().toLowerCase(Locale.ROOT);
        }
    }
}
~~~

Run:

~~~bash
java NestedHelperDemo.java
~~~

**Stdout:**

~~~text
java
~~~

This is also a complete single-file program and uses `String.strip()` (available since Java 11).

Differences between helper styles:

| Helper Placement | Typical Access Scope | When Appropriate |
| --- | --- | --- |
| `private static` **method** in the main class | Only from the enclosing class | One small processing step, few related functions |
| Non-`public` **top-level class** in the same file | Accessible by other types in the same package if members allow | A group of algorithms or an independent data type, not yet needing a separate file |
| `private static class` **nested** in the main class | Usable only within the enclosing class (including nested members with appropriate access) | Helpers tightly tied to one class that you want to hide from the package |
| **Instance** method on an object | According to access modifiers and created object | Need to store and use per-object state, not just static calculations |

**Terminology note:** `TextHelper` is a *nested class*, not a second top-level class. Here `static` means the nested class **does not require an instance of `NestedHelperDemo`** to be created/used; that modifier is not allowed on a top-level class. By contrast, a non-`static` **inner class** is bound to an instance of the enclosing class, so it is not the default choice for standalone utility helpers.

## 5. How Does Running Source Directly Differ from Compiling with `javac`?

Since Java 11, you can run a source file directly with `java File.java` (JEP 330). This remains a practical tool for lessons, small experiments, or compact utilities. Compiling with `javac` continues to be used in projects with formal builds and tests.

| Operation | Direct run `java ScoreReport.java` | `javac ScoreReport.java` then `java ScoreReport` |
| --- | --- | --- |
| Input to launcher | Path to the `.java` **source file** | Compiled **class name** (binary class name) |
| Compilation | Launcher compiles eligible source code before running | `javac` performs a separate compilation step |
| `.class` generated in working directory | Normally does not create `.class` files beside source because the launcher compiles into memory | For the package-less example, creates `ScoreReport.class` and `ScoreMath.class` |
| Startup class selection | For ordinary source code, selects the **first top-level class** in the file | Selects the **named class** specified in the `java` command |
| Edit source and re-run | Calling `java File.java` recompiles from source | Must re-run `javac` to update bytecode before `java ClassName` |
| Use cases | Small programs, quick checks, learning examples | Separated build steps, testing, packaging, deployment |

**Declaration order matters in source-file mode.** For examples using Java 11 syntax, place the class with `main` before any top-level helper classes. When running `java ScoreReport.java`, the launcher selects the first top-level class; if you place `ScoreMath` first and it lacks `main`, a launch error can occur. Meanwhile, `java ScoreReport` after compilation selects the class by **name** and does not depend on top-level declaration order in the source file.

**Version scope distinction:** In Java 11, direct source execution focuses on a single file and does not automatically locate other `.java` files to compile. Starting in JDK 22, the launcher adds support for **multi-file source programs** when the source/package layout satisfies the rules (JEP 458). Therefore, you should not state generally that all modern Java versions can run only one source file. This lesson only requires **organizing multiple classes/helpers inside a single file**, and that approach works on both Java 11 and modern versions.

**`main` syntax:** `public static void main(String[] args)` continues to run on modern JDKs; newer JDKs add shorter entry-point options, but those do not apply automatically to source code that must stay compatible with Java 11.

If compiling on a newer JDK and you need to verify the code still uses Java 11 syntax/APIs, you can run (when the active `javac` still supports release 11):

~~~bash
javac --release 11 ScoreReport.java
java ScoreReport
~~~

The `--release 11` option checks target syntax and APIs during compilation; to verify deployment compatibility, test on the actual required JVM. `--enable-preview` is not needed for the examples in this lesson.

## 6. File Structure Rules to Remember

### 6.1. Placement of `package`, `import`, and Classes

For an ordinary Java source file, the general layout is:

~~~java
package example;                // If using a package, declare it before imports.
import java.util.Locale;       // Imports come before top-level declarations.

public class MainApp {
    public static void main(String[] args) {
        System.out.println(Helper.label("java"));
    }
}

final class Helper {
    private Helper() {}

    static String label(String value) {
        return value.toUpperCase(Locale.ROOT);
    }
}
~~~

This example **includes `package example;`**, so running it from a project with package directories differs from the package-less examples above. With a directory layout `src/example/MainApp.java`, you can compile and run from the project root as follows:

~~~bash
javac -d out src/example/MainApp.java
java -cp out example.MainApp
~~~

Stdout:

~~~text
JAVA
~~~

In this layout, `javac -d out` places the `.class` files into the `out/example/` subdirectory according to the package; `java -cp out example.MainApp` uses the fully qualified class name. `Helper` still resides in the **same source file** as `MainApp` and in the same package.

### 6.2. Top-Level Class and File Name Rules

- Under standard filesystem source compilation (`javac`), **only one top-level type may be declared `public` in a file**, and the file name must match that `public` type: `public class MainApp` -> `MainApp.java`.
- Other top-level classes may be declared non-`public`, such as `class Helper` or `final class Helper`. They have package-private access.
- You **cannot** declare `private class Helper` or `static class Helper` at the top level. Those `private` and `static` modifiers apply to classes **nested inside** another class, not sibling top-level classes.
- Two top-level classes can call each other according to package and member access rules, even when they live in the same file.
- Non-`public` top-level classes **are not required** to share the file name. Only the `public` class provides the cleanest naming convention for use with `javac`.
- The source-file launcher has some special rules for source naming and class selection compared to `javac`, but **naming the file after the main class** keeps both execution methods consistent and clear.
- An `import` cannot be placed after a class declaration. `import` statements belong above top-level declarations.

### 6.3. Calling Helpers: `static` and Non-`static`

Illustrative snippet (**not a standalone program**):

~~~java
class Demo {
    static void mainStep() {
        // Only static helpers can be called directly.
        int doubled = doubleValue(3);

        // Instance helpers must be called through an object.
        Demo demo = new Demo();
        int tripled = demo.tripleValue(3);
    }

    private static int doubleValue(int n) {
        return n * 2;
    }

    private int tripleValue(int n) {
        return n * 3;
    }
}
~~~

Inside `static main`, calling an instance method requires an appropriate object. Marking every method `static` merely to avoid creating an object is wrong when the helper genuinely needs per-instance state.

## 7. Designing `main` and Helpers so the Program Scales Cleanly

A practical layout for a single-file program:

1. `main` **reads arguments / receives input**, calls helpers with valid data, and **prints results or handles errors at the CLI boundary**.
2. Helpers perform **a specific task**, named after the result/action (`parseThreshold`, `countAtLeast`, `formatResult`), take data via parameters, and return clear results.
3. Prefer helpers **free of input/output or global variables**, especially pure calculations. Such helpers can be tested solely via inputs and outputs.
4. Use `private` for internal-only helper methods; use package-private for top-level helper classes shared within a package; use nested `private` classes when tighter encapsulation is needed.
5. Minimize `static` mutable fields sharing state across calls. For programs needing state, pass an object or create a class with explicit instance state.
6. When helpers grow numerous, are used by multiple classes, or need their own lifecycle/tests, **extract them to separate files** in the same package or an appropriate project structure; "single file" is just a sensible organization while scope remains small.

In `ScoreReport`, the average calculation **does not** need to know where command-line arguments came from, nor does it format output itself. Conversely, `main` does not need to care about the counting algorithm. Separating these two responsibilities lets you change the CLI interface without touching the algorithm, or test the algorithm without running the whole program.

## 8. Common Errors and Fixes

| Symptom or Mistake | Cause | Fix |
| --- | --- | --- |
| `javac` reports a `public` class must be in a file of the same name | File `A.java` contains `public class B` | Rename the file to `B.java` or align the main class name |
| `javac` reports two `public` classes in one file | Violates filesystem top-level file rules | Keep one `public` top-level class and make helpers package-private, or split files |
| `non-static method ... cannot be referenced from a static context` | Calling an instance helper directly from `static main` | If logic needs no state, consider `static`; if it needs state, create an object and call it |
| `java ScoreReport` cannot find main class | Not compiled yet or wrong classpath/package | Run `javac` first and use the proper class/package name; or run `java ScoreReport.java` |
| `java ScoreReport.java` does not run the right `main` | The first top-level class in the source file is not the main class | Place the entry-point class before top-level helpers |
| Helper is inaccessible due to misplaced `private` | Confusing top-level classes with nested classes | Top-level classes are typically package-private; nested helpers can be `private static class` |
| `NumberFormatException` when reading `args[0]` | Argument string cannot be parsed as a number | Validate argument count and catch/explain parse errors near the CLI boundary |
| Source edited, but `java MainClass` still shows old output | Not recompiled; running stale `.class` files | Run `javac MainClass.java` before running by class name |
| Tests depend on environment decimal separator | `printf` uses default locale | Pass `Locale.ROOT` when fixed-format output is required |
| Helpers call `System.exit` or write to console everywhere | Mixing business logic with orchestration | Let helpers return values or throw appropriate exceptions; `main` decides display and exit code |
| Assuming every JDK's source launcher has Java 11's exact limits | Later JDKs added multi-file source support | Consult launcher docs for the **exact JDK you run** and project requirements |

Do not shadow different classes with identical names in the same package, whether across files or within the same file; Java identifies classes by name and package, not by text block.

## 9. Self-Check with Three Practice Exercises

**Exercise 1 — Helper method in one class.** Modify `GreetingApp` to accept two arguments `firstName` and `lastName`, then call `private static String fullName(...)`. Ensure `main` only reads and prints, while name concatenation happens in the helper. Expected: `java GreetingApp.java An Nguyen` prints `Hello, An Nguyen!` if you keep `makeGreeting` from Section 2 and add the name-joining helper.

**Exercise 2 — Second helper class in the same file.** In `ScoreReport.java`, add `static int maximum(int[] values)` to `ScoreMath`, requiring a non-empty array. Call the helper from `main` and add the line `max=10` after the existing three lines. Keep a single `public` top-level class, and compare both ways of running.

**Exercise 3 — Recognizing class-selection errors.** Move the entire `ScoreMath` declaration above `ScoreReport` in the same file (in a temporary test copy). Compare `java ScoreReport.java` with `javac ScoreReport.java` followed by `java ScoreReport`. Explain why source-file mode can fail to select the entry point even though the compiled version still runs properly by class name.

### Completion Checklist

- File name, `public` class, and run command match.
- `main` is in the intended startup class; for `java File.java`, that class precedes top-level helpers.
- `import` statements appear before class declarations; if `package` is present, it comes first.
- Helpers hold appropriate responsibilities with the narrowest practical access scope.
- No confusion between `static` and instance members, or between top-level helpers and nested helpers.
- Tested both `java File.java` and `javac` -> `java ClassName` when the environment calls for it.
- Checked stdout, argument input errors, and target Java level.
- When consulting online docs, matched the exact Java version rather than extrapolating old behavior to newer JDKs.

## Official and Still-Applicable References

- [Oracle: The `java` Command in Java 11](https://docs.oracle.com/en/java/javase/11/tools/java.html) — `main`, source-file mode, first-class selection, and argument passing.
- [Oracle: The `javac` Command in Java 11](https://docs.oracle.com/en/java/javase/11/tools/javac.html) — source file compilation and compiler options.
- [Java Language Specification §7 (Java 11)](https://docs.oracle.com/javase/specs/jls/se11/html/jls-7.html) — compilation units, `package`, `import`, multiple top-level declarations, and file naming constraints.
- [OpenJDK JEP 330](https://openjdk.org/jeps/330) — direct execution of a single source file introduced in Java 11.
- [Oracle: The `java` Command in Java 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html) — how the modern source launcher works and its extensions.
- [Dev.java: Launching Simple Source-Code Programs](https://dev.java/learn/first-steps/first-java-code/launch-simple-source-code-programs/) — current guide, including multi-file program execution from JDK 22.

**Key takeaway:** For Java 11 programs in **one file**, keep `main` clear, place helpers close to where they are used, choose sensible access scopes, and keep class/file/command names consistent. When functionality grows, extracting classes into separate files is the natural next step, while the principles of separating responsibilities remain the same.