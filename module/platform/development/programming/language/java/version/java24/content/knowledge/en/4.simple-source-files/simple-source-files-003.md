# Fields, Methods, and Implicitly Declared Classes in Simple Source Files

> **Chapter:** Simple Source Files — `JAVA_VERSION_JAVA24`. This lesson delves into how Java understands **fields**, **methods**, and **implicitly declared classes** when a source file has no enclosing `class` declaration. This content belongs to the language fundamentals for learning and experimenting with Java 24, before applying other new JDK capabilities such as Stream Gatherers, the Class-File API, or virtual threads.

**Version milestones to distinguish:** In **JDK 24**, the feature is named *Simple Source Files and Instance Main Methods*, under **JEP 495 — Fourth Preview**. Starting in **Java 25**, the feature was **standardized** under **JEP 512**, named *Compact Source Files and Instance Main Methods*. The field, method, and implicit class structure described below still applies to modern Java; differences in run flags and the `IO` library are noted clearly to avoid relying on syntax valid only in preview.

## 1. Lesson Objectives

After this lesson, you will be able to:

1. Recognize a `simple source file` and explain why Java still has a class even though the source code contains no `class` declaration.
2. Declare, initialize, and use **instance fields**, **static fields**, **instance methods**, and **static methods** directly in the file.
3. Understand the relationship between `void main()`, the object created by the launcher, the `this` keyword, and state lifecycle.
4. Distinguish **members of the implicit class** from **local variables inside a method**.
5. State the limitations of the implicit class, recognize common errors, and migrate an example to a named class as a project grows.
6. Run examples with **JDK 24 with preview enabled** and with **standardized JDK 25 and later**.

**Prerequisites:** Basic knowledge of variables, data types, methods, and running a `.java` file in the terminal. No need to create packages, modules, build tools, or an IDE.

## 2. A File Without Writing `class` Is Still Compiled into a Class

Consider the `Greeting.java` file below:

~~~java
String greeting = "Xin chào";

String message(String name) {
    return greeting + ", " + name + "!";
}

void main() {
    System.out.println(message("Java"));
}
~~~

There is no `public class Greeting { ... }`, yet the program still has an object's structure:

- `greeting` is an **instance field**, storing the object's data.
- `message(String name)` is an **instance method**, using the `greeting` field.
- `main()` is also an **instance method**, selected by the Java launcher to start the program.
- The compiler **implicitly declares a class** containing all three members.

Output when run:

~~~text
Xin chào, Java!
~~~

You can think of it as *conceptually equivalent* to the following explicit class (the name `GreetingConcept` is for illustration only):

~~~java
final class GreetingConcept {
    String greeting = "Xin chào";

    String message(String name) {
        return greeting + ", " + name + "!";
    }

    void main() {
        System.out.println(message("Java"));
    }
}
~~~

This equivalent snippet is **not verbatim compiler-generated code** and cannot be used as an actual API. The name of the implicit class is determined by the system and cannot be referenced in the Java source code of the simple source file, even if the `.class` file is saved under a name derived from the source file.

~~~mermaid
flowchart TD
    A["Greeting.java<br/>Fields + methods"] --> B["Compiler<br/>creates implicit class"]
    B --> C["Final class<br/>in unnamed package"]
    C --> D["Java launcher<br/>creates an instance"]
    D --> E["Calls instance main()"]
    E --> F["message() reads<br/>greeting field"]
~~~

### Running by Version

Verify the active JDK:

~~~shell
java --version
javac --version
~~~

If using **exact JDK 24**, run from the directory containing `Greeting.java`:

~~~shell
java --enable-preview --source 24 Greeting.java
~~~

`--enable-preview` enables JEP 495 and `--source 24` specifies the matching language level. To compile separately, use:

~~~shell
javac --enable-preview --release 24 Greeting.java
~~~

When running class files compiled from preview, the JVM of the same version must also have `--enable-preview` enabled. For learning from source, prefer running `Greeting.java` directly as above because you do not rely on the implementation name of the implicit class.

If using **JDK 25 or later**, this syntax is already a standard feature:

~~~shell
java Greeting.java
~~~

**Do not confuse two concepts:** `java Something.java` (*source-file mode*) has existed since Java 11 and works with normally named classes as well. What was a preview feature in JDK 24—and then standardized in JDK 25—is the ability to write **fields and methods without an enclosing class declaration**.

## 3. Declaring Fields: Data Held in the Object

Fields are declared outside methods yet still reside in the implicit class. They follow the same rules as fields in an explicit Java class:

| Declaration | Member kind | Scope and characteristics |
|---|---|---|
| `int total = 0;` | Instance field | Each instance has its own copy of the data. |
| `private String label = "Java";` | `private` instance field | Only code inside the implicit class can access it directly. |
| `static int shared = 0;` | Static field | Belongs to the implicit class, not tied to individual instances. |
| `private static final int MAX = 10;` | Constant static field | Commonly declares constants used as configuration by methods. |
| `int count;` | Uninitialized instance field | Java sets the default value of `int` to `0`. |

**Omitting `class` does not turn every variable into a local variable.** Only variables declared *inside a method body* are local variables.

Example:

~~~java
int count = 0; // Instance field, persists for the object's lifetime

void increase() {
    int step = 2; // Local variable, exists only during the method call
    count += step;
}

void main() {
    increase();
    increase();
    System.out.println(count);
}
~~~

Output:

~~~text
4
~~~

Both calls to `increase()` act on **the same `count` field** of the object created by the launcher. In contrast, `step` is reinitialized each time a call to `increase()` starts.

**Access scope:** Omitting `public`/`private` on a field or method means the member has *package-private* access by default. You can add `private`, `public`, or `static` to members when appropriate; however, the implicit class **has no name that other classes can call via a class name** as a public API. Therefore, `public` here does not turn a simple source file into an easily reusable library type.

## 4. Instance Methods and Static Methods

Because methods placed directly in a simple source file are **members of the implicit class**, `static` rules apply normally.

~~~java
private static final int MULTIPLIER = 2;
int current = 3;

static int doubleOf(int value) {
    return value * MULTIPLIER;
}

int calculate() {
    return doubleOf(current);
}

void main() {
    System.out.println(calculate());
}
~~~

Output:

~~~text
6
~~~

- `doubleOf` is a `static` method, using its passed argument and the `static` field `MULTIPLIER`.
- `calculate` is an **instance** method, reading the `current` field of the current object.
- `main()` is also an **instance** method, so it can call `calculate()` without manually instantiating an object.
- The `this` keyword remains valid inside instance methods; writing `this.current` emphasizes that the data belongs to the running object.

### Error When Mixing `static` with Instance

**Invalid** example:

~~~java
int total = 5;

static void main() {
    System.out.println(total); // Error: referencing an instance field from static context
}
~~~

`static main()` has no current object (no `this`), so it cannot directly read the instance field `total`. For problems that need to maintain state in the implicit class, the natural fix is changing it to `void main()`:

~~~java
int total = 5;

void main() {
    System.out.println(total);
}
~~~

Do not fix this by slapping `static` on every field and method just to get past the error: doing so changes the meaning of state and can make code harder to extend later.

## 5. Complete Practice Exercise: Stateful Score Report

Create the file `ScoreReport.java`:

~~~java
private static final int MAX_SCORE = 10;

private int count = 0;
private int sum = 0;

private void addScore(int score) {
    if (score < 0 || score > MAX_SCORE) {
        throw new IllegalArgumentException("Điểm phải từ 0 đến 10");
    }

    count++;
    this.sum += score;
}

private double average() {
    return count == 0 ? 0.0 : (double) sum / count;
}

void main() {
    addScore(8);
    addScore(10);

    System.out.println("Số điểm: " + count);
    System.out.println("Tổng điểm: " + sum);
    System.out.println("Trung bình: " + average());
}
~~~

Run on **JDK 24**:

~~~shell
java --enable-preview --source 24 ScoreReport.java
~~~

Or on **JDK 25+**:

~~~shell
java ScoreReport.java
~~~

Output:

~~~text
Số điểm: 2
Tổng điểm: 18
Trung bình: 9.0
~~~

Lifecycle walkthrough:

1. The launcher loads the implicit class and selects the valid `main()`.
2. Because `main()` is an instance method, the launcher creates an instance using the **default no-argument constructor**.
3. The instance fields `count` and `sum` are initialized to `0`; the `static final MAX_SCORE` field has the value `10`.
4. `main()` calls `addScore` twice on the same object, so the instance fields accumulate.
5. `average()` reads the current state; casting `(double)` avoids integer division.

Each rerun with a `java ...` command is a fresh launch with fresh state; **instance fields do not automatically persist to disk and are not retained across program runs**.

### Extended Practice

Try changing the second score to `11`. The program throws `IllegalArgumentException` due to input validation. Next, change `void main()` to `void main(String[] args)` and read the first score from `args[0]`:

~~~java
void main(String[] args) {
    int first = args.length > 0 ? Integer.parseInt(args[0]) : 8;
    addScore(first);
    addScore(10);
    System.out.println("Trung bình: " + average());
}
~~~

This snippet replaces **only the `main` method** in `ScoreReport.java`, keeping the other fields and methods unchanged. Run:

~~~shell
# JDK 24
java --enable-preview --source 24 ScoreReport.java 6
~~~

~~~shell
# JDK 25+
java ScoreReport.java 6
~~~

The output will be `Trung bình: 8.0`. If the argument is not an integer, `Integer.parseInt` throws `NumberFormatException`; a real-world application should guide the user or handle input errors.

## 6. What Are the Characteristics of an Implicitly Declared Class?

A file with methods outside an explicit class declaration is treated as a simple source file in JDK 24. The compiler generates **an implicit top-level class** according to these rules:

| Property | Behavior |
|---|---|
| Class name | Determined by the implementation environment; cannot be referenced by name from the Java source code itself. |
| Class kind | Top-level class, **`final`** by default, non-abstract. |
| Location | Resides in the **unnamed package** and **unnamed module**. |
| Inheritance | Directly extends `java.lang.Object`; cannot declare its own `extends`/`implements`. |
| Instantiation | Has a default no-argument constructor; cannot declare additional explicit constructors. |
| Members | Fields, methods, nested classes/types, and interfaces declared in the file are members of the implicit class. |
| Entry point | Must have a valid `main` method to run. |
| Initializer blocks | Cannot directly declare `static { ... }` or `{ ... }` as class initializer blocks; can still initialize fields with expressions. |

**Practical consequence:** You cannot write `new ScoreReport()` inside the simple source file merely because the file is named `ScoreReport.java`. The file name is for saving and launching; the implicit class name is not a declared identifier usable in Java expressions. `this` still works inside instance methods because the launcher already created the object.

### Named Nested Types Can Still Be Declared

A simple source file can contain a `record` declaration as a **member type of the implicit class**. For example, `RecordExample.java`:

~~~java
record Course(String name, int score) {}

void main() {
    Course course = new Course("Java", 9);
    System.out.println(course.name() + ": " + course.score());
}
~~~

Output:

~~~text
Java: 9
~~~

Here `Course` is an **explicitly declared, named type**, so calling `new Course(...)` is allowed. The enclosing implicitly declared class, however, cannot be referenced by name. `record` was already standardized Java syntax prior to JDK 24; only placing a member type declaration directly in a simple source file falls under JDK 24's JEP 495.

## 7. How Does the Java Launcher Select the `main` Method?

JDK 24 permits more valid `main` forms than traditional syntax. For this lesson, you need to know:

- `void main()`: instance, no parameters — **valid**.
- `void main(String[] args)`: instance, accepts arguments — **valid**.
- `static void main()`: static, no parameters — **valid**.
- `public static void main(String[] args)`: traditional syntax — **valid**.
- `private void main()`: **not selected as an entry point**; if no other valid `main` exists, the compiler reports an error.

If both valid `main(String[] args)` and `main()` exist, the launcher **prefers the version with the `String[]` parameter**, even when no arguments are passed. Example:

~~~java
void main() {
    System.out.println("Không tham số");
}

void main(String[] args) {
    System.out.println("Có mảng args, số phần tử = " + args.length);
}
~~~

Running this source file with the proper version flags prints:

~~~text
Có mảng args, số phần tử = 0
~~~

A typical small program should declare only **one** clear `main` method to reduce confusion.

## 8. Common Errors

| Error or symptom | Explanation | Solution |
|---|---|---|
| JDK 24 reports preview feature disabled | Used an implicit class without enabling preview | Use `java --enable-preview --source 24 File.java` or `javac --enable-preview --release 24 File.java`. |
| `int x = 1;` sits alone in the file with no methods at all | A simple source file must contain at least one method and have a launchable `main` | Add a valid `void main()` method. |
| Statement `System.out.println("Hi");` placed directly outside any method | That is a **statement**, not a member declaration | Move the statement inside `main()` or an appropriate method. |
| `static void main()` directly uses an instance field | Static context has no `this` | Use an instance `main()` or redesign how data is passed. |
| Writing a constructor using the source file name | The implicit class has no name usable in code | Use the default constructor invoked by the launcher; if you need custom constructors, move to an explicit class. |
| Writing `package demo;` at the top of a simple source file | This compilation unit belongs to the unnamed package | Move members into a named class and create a real package structure. |
| `private void main()` is the only `main` method | `private` is not an eligible access level for a launchable main | Remove `private` from `main`. |
| Using `println("Hi")` on JDK 25+ gives a method-not-found error | JDK 24's automatic static import of `java.io.IO` changed upon standardization | Use `System.out.println("Hi")` or `IO.println("Hi")` on JDK 25+. |
| Running a preview `.class` compiled on JDK 24 on another JVM generation | Preview bytecode is tied to its release version | Recompile on the target JDK; do not treat preview class files as long-term compatible artifacts. |

## 9. Key Changes from Java 24 to Java 25 and Later

Because this module studies **Java 24** mechanics, you need to understand the feature's history while writing code that stays useful today.

| Aspect | JDK 24 — JEP 495 | JDK 25+ — JEP 512 |
|---|---|---|
| Official name | *Simple Source Files and Instance Main Methods* | *Compact Source Files and Instance Main Methods* |
| Status | **Fourth Preview** | **Standard feature** |
| Running a file with `void main()` | `java --enable-preview --source 24 File.java` | `java File.java` |
| Fields/methods outside `class` declaration | Belong to the implicit class | Still belong to the implicit class |
| Importing types from `java.base` | Automatic in simple source files | Continues automatically in compact source files |
| Short console output helper | Has `println(...)` implicitly static-imported from `java.io.IO` | `IO` moved to `java.lang.IO`; must write `IO.println(...)` or add explicit static import |
| `System.out.println(...)` | Valid | Valid |

Example **only to understand JDK 24 preview**:

~~~java
void main() {
    println("Xin chào"); // JDK 24: implicit static import of java.io.IO
}
~~~

Equivalent code **on Java 25 and later**:

~~~java
void main() {
    IO.println("Xin chào"); // java.lang.IO; static methods are not implicitly imported
}
~~~

The most portable style across versions is:

~~~java
void main() {
    System.out.println("Xin chào");
}
~~~

That is why the main examples in this lesson use `System.out.println`. They avoid depending on the specific `IO` changes during standardization. When developing new projects, prefer a **supported JDK** and standardized syntax; JDK 24 is suitable when you need to learn or verify behavior for that release.

## 10. When to Move to a Named Class?

Simple/compact source files are convenient for exercises, scripts, algorithm demos, and single-file programs. When you need an API used by other classes, an explicit package, parameterized constructors, interfaces, multi-class object models, or complex build systems, convert the members into a **named class**.

Example converting `ScoreReport` into explicit Java code that runs even on widely supported older JDKs:

~~~java
public class ScoreReport {
    private int count = 0;
    private int sum = 0;

    private void addScore(int score) {
        count++;
        sum += score;
    }

    private double average() {
        return count == 0 ? 0.0 : (double) sum / count;
    }

    public static void main(String[] args) {
        ScoreReport report = new ScoreReport();
        report.addScore(8);
        report.addScore(10);
        System.out.println("Trung bình: " + report.average());
    }
}
~~~

Because the class is now explicitly declared as `ScoreReport`, you can call `new ScoreReport()`. The traditional `public static void main(String[] args)` suits cases needing broader compatibility across Java environments and tools.

Run:

~~~shell
javac ScoreReport.java
java ScoreReport
~~~

This is the standard `javac` → `java` workflow for programs with named classes, **without requiring the simple source file preview flags**.

## 11. Self-Assessment Exercises

1. **Fields vs. local variables:** Write `Visits.java` with a field `int visits = 0;` and a method `visit()` that increments `visits`. Call it three times in `main()`; explain why the result is `3`.
2. **Static vs. instance:** Add `static final int LIMIT = 5;` and an instance method `boolean canVisit()` returning `visits < LIMIT`. Identify which members can use `this`.
3. **Distinguishing the implicit class:** Declare `record Item(String name) {}` in the same file, instantiate `new Item("Sách")` in `main`, and explain why you cannot instantiate the implicit class using the file name.
4. **Testing entry points:** Define both `void main()` and `void main(String[] args)` and observe which method is invoked.
5. **Version migration:** Use `System.out.println` so the program has identical source code on JDK 24 preview and standardized JDK 25+; change only the **launch command**, and compare the output.
6. **Converting to an explicit class:** Wrap the fields and methods of `Visits.java` inside `class Visits`, add `public static void main(String[] args)`, and run with `javac` and `java`.

You have mastered this lesson when you can determine whether **each declaration belongs to the object, the class, or a method**, explain the origin of the implicit class, and know which versions require enabling preview without conflating every concise syntax with a feature already finalized in JDK 24.

## References

1. Oracle, [Simple Source Files and Instance Main Methods — Java 24](https://docs.oracle.com/en/java/javase/24/language/simple-source-files-and-instance-main-methods.html) — describes implicit classes, fields/methods, `main`, and `java.io.IO` in the preview release.
2. Oracle, [Java 24 — Preview JLS: Simple Source Files and Instance Main Methods](https://docs.oracle.com/en/java/javase/24/docs/specs/simple-source-files-instance-main-methods-jls.html) — specification for compilation units and implicitly declared classes.
3. Oracle, [Preview Features — Java 24](https://docs.oracle.com/en/java/javase/24/language/preview-language-and-vm-features.html) — `--enable-preview`, `--release`/`--source` flags.
4. Oracle, [Compact Source Files and Instance Main Methods — Java 25](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html) — standard feature form and usage of `java.lang.IO`.
5. Oracle, [Java Language Changes by Release — Java 25](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html) — confirms JEP 512 standardization and compares changes from JDK 24.
