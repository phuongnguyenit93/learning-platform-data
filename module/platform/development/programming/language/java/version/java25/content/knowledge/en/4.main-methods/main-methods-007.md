# Applying Instance main in Explicit Classes and Compact Source Files

> **Chapter:** Main Methods
> **Scope:** Java 25, JEP 512 — *Compact Source Files and Instance Main Methods*. This lesson focuses on syntax and behavior that are **official** in Java 25, without applying rules from old preview releases where they have changed.
> **Practical goal:** Choose between an instance `main` in an explicitly declared class and a `main` in a compact source file; run, test, scale programs, and avoid launch errors.

## 1. Problem: Same Starting Point, Different Program Structure

Before Java 25, many Java examples started with:

~~~java
public class Hello {
    public static void main(String[] args) {
        System.out.println("Hello!");
    }
}
~~~

This pattern **remains valid, remains supported, and remains appropriate** for applications, libraries, or frameworks needing a conventional entry point. It is not obsolete syntax that needs to be removed.

Java 25 finalizes **JEP 512**: `main` is no longer required to be `public static` or accept `String[]`. Additionally, a file can directly contain methods and fields without declaring an enclosing class; the compiler generates an **implicitly declared class** for that file.

These two capabilities are **independent**:

1. **Instance `main` in an explicit class:** the class still has a name, and can have a package, constructors, fields, and methods; only the program's entry point is an instance method.
2. **Compact source file:** omits the `class` declaration; file-level members belong to an implicit class. The file typically contains `void main()` or `void main(String[] args)` so it can be launched.

They address two different needs: keeping clear structure while reducing `static` in small examples/tools; or writing a very short single-file program without building a class yet.

### Learning Outcomes

After this lesson, you will be able to:

- Write and run `void main()` or `void main(String[] args)` in an **explicitly declared class**.
- Write and run a **compact source file** with fields, methods, command-line arguments, and `java.lang.IO`.
- Explain how Java 25 chooses between `main(String[])` and `main()`, as well as constructor requirements for instance `main`.
- Distinguish import capabilities, class names, packages, reusability, and distribution.
- Convert a compact program into an explicit class when the codebase begins to grow.
- Identify Java 21–24 preview-stage examples that no longer accurately reflect Java 25.

## 2. Core Rules of JEP 512 in Java 25

| Aspect | Java 25 allows | Limitations to remember |
| --- | --- | --- |
| Return type | `void` | `int main()` is not a launchable `main`. |
| Parameters | No parameters, or one `String[]`; `String...` is equivalent to `String[]` | No launcher overload for `List<String>` or two arbitrary parameters. |
| Modifier | `static` **or** instance | For instance `main`, the launcher must be able to create a valid object. |
| Access permission | `public`, `protected`, or package-private | `private main` is not a launchable method. |
| Where declared | Explicit class or implicit class from a compact source file | A compact class is not a public API importable by name. |
| Priority order | `main(String[])` before `main()` | Does not prioritize `static` before instance as some old articles described. |
| Release | **Final in Java 25** | No `--enable-preview` needed for the examples in this lesson. |

Eligible methods may also declare `throws` and be inherited under Java rules. In the hands-on sections, we intentionally declare a single `main` directly per file so code stays predictable.

**Entry point selection rule:** first look for a valid `main(String[])` (which may be written `String...`). Only if absent, look for a valid `main()`. If the selected method is an instance method, the launcher creates an instance of the launched class using an **accessible no-argument constructor** before invoking `main`.

~~~mermaid
flowchart TD
    A["java launcher picks initial class"] --> B{"Valid main(String[]) exists?"}
    B -->|"Yes"| C["Select main(String[])"]
    B -->|"No"| D{"Valid main() exists?"}
    D -->|"Yes"| E["Select main()"]
    D -->|"No"| F["Report missing launchable main error"]
    C --> G{"Selected method is static?"}
    E --> G
    G -->|"Yes"| H["Invoke directly"]
    G -->|"No"| I["Create instance via valid 0-arg constructor"]
    I --> J["Invoke instance main"]
~~~

This is a **launch protocol**, not a change to the semantics of all Java methods. Overloads named `main` still obey Java rules for method signatures, inheritance, and access.

## 3. Approach 1: Instance main in an Explicit Class

### 3.1. Minimal Example with a Class

Save `Greeter.java`:

~~~java
// Greeter.java — Java 25
public class Greeter {
    void main() {
        IO.println("Xin chào Java 25!");
    }
}
~~~

Run directly from the source file:

~~~bash
java Greeter.java
~~~

Or compile and then run the class:

~~~bash
javac Greeter.java
java Greeter
~~~

In Java 25, `void main()` here is an **instance method**: no `static`, no `String[] args`, and no `public` modifier needed. The class is still explicitly declared via `public class Greeter`.

If a package is needed, the source file still uses standard syntax:

~~~java
// src/main/java/com/example/tool/Greeter.java
package com.example.tool;

public class Greeter {
    void main() {
        IO.println("Chạy trong package com.example.tool");
    }
}
~~~

~~~bash
javac -d out src/main/java/com/example/tool/Greeter.java
java -cp out com.example.tool.Greeter
~~~

A named class is appropriate when a program needs packages, per-class testing, reuse from other code, or integration into an existing project structure.

### 3.2. Using Fields and Instance Helpers Naturally

~~~java
// ReportCli.java
public class ReportCli {

    private final String prefix = "[REPORT]";
    private int processed;

    void main(String[] args) {
        if (args.length == 0) {
            IO.println("Usage: java ReportCli.java <item>...");
            return;
        }

        for (String item : args) {
            emit(item);
        }
        IO.println("Đã xử lý: " + processed);
    }

    private void emit(String item) {
        IO.println(prefix + " " + item);
        processed++;
    }
}
~~~

Run:

~~~bash
java ReportCli.java apple banana
~~~

Expected output:

~~~text
[REPORT] apple
[REPORT] banana
Đã xử lý: 2
~~~

Instance `main` calls `emit` directly and accesses `prefix` and `processed` without turning every helper/field into `static`. The class still has a name, so logic can later be moved into a separate service for testing; **do not** treat the launcher as a dependency injection container just because instance `main` exists.

### 3.3. Constructor: Key Difference from Static main

To launch an instance method, Java must create an instance first. Example:

~~~java
// LaunchWithConstructor.java
public class LaunchWithConstructor {

    private final String greeting;

    public LaunchWithConstructor() {
        this.greeting = "Xin chào!";
    }

    void main() {
        IO.println(greeting);
    }
}
~~~

~~~bash
javac LaunchWithConstructor.java
java LaunchWithConstructor
~~~

This is valid because there is an **accessible, no-argument** constructor. If the class only has `LaunchWithConstructor(String greeting)`, the launcher cannot supply the argument and invocation of the instance `main` fails. This **differs** from `static main`: invoking a static method does not require creating an instance.

A counterexample solely to explain the failure:

~~~java
// Only to recognize the runtime error at launch, NOT a pattern to use.
class WrongConstructor {
    WrongConstructor(String name) {}

    void main() {
        IO.println("Sẽ không được chạy qua instance launch thông thường");
    }
}
~~~

Do not add an artificial empty constructor that leaves state invalid just to "get past the launcher." For programs with complex dependencies, using `public static void main(String[] args)` as the composition root and constructing objects/services via parameterized constructors remains a completely sound design.

## 4. Approach 2: Compact Source File Without a Class Declaration

### 4.1. Minimal Example

Save the exact content below into `HelloCompact.java`:

~~~java
// HelloCompact.java — no class declaration
void main() {
    IO.println("Xin chào từ compact source file!");
}
~~~

Run:

~~~bash
java HelloCompact.java
~~~

This is a **compact source file**, containing a method not enclosed in an explicitly declared class. The compiler treats file-level members as members of an **implicitly declared class**.

### 4.2. Compact Source Still Has Instance State and Helpers

~~~java
// DailyChecklist.java
int done;

void mark(String task) {
    done++;
    IO.println(done + ". " + task);
}

void main() {
    mark("Kiểm tra cấu hình");
    mark("Chạy smoke test");
    mark("Xác minh đầu ra");
    IO.println("Tổng cộng: " + done);
}
~~~

~~~bash
java DailyChecklist.java
~~~

A compact source file is not "Java script" with classless global variables. Under the hood, `done` is an **instance field**, and `mark` and `main` are **instance methods** of the implicit class. The code still obeys Java's types, access modifiers, and rules.

### 4.3. Properties of an Implicitly Declared Class

According to Java SE 25:

- It is a **final top-level class** in the **unnamed package**, belonging to the **unnamed module**.
- It extends `java.lang.Object` and declares no implemented interfaces.
- It has a default **no-argument** constructor and no other constructors.
- It contains the fields, methods, and nested types declared directly in the compact source file.
- It must have a valid `main` to run the program.
- It cannot be **named from Java source code** to be used as an ordinary API type; do not use `new HelloCompact()` in other source files as a library contract.

The JDK may emit a `HelloCompact.class` file when compiled directly; the compiler-chosen class name is an implementation detail, **not a public API name for other packages to depend on**. Prefer `java HelloCompact.java` when sharing a source-file program.

**Do not apply `package com.example;` directly to turn an implicitly declared class into a class in a named package.** When an explicit package/constructor or reuse from other modules is needed, convert to an explicit class as shown in section 10.

## 5. Quick Comparison of the Two Approaches

| Criterion | **Explicit class + instance main** | **Compact source file + instance main** |
| --- | --- | --- |
| Typical file | `Greeter.java` containing `class Greeter { void main() {...} }` | `HelloCompact.java` directly containing `void main() {...}` |
| Class name in source | Yes, chosen by developer | No; compiler generates implicit class |
| Package | Can belong to a named package | Unnamed package |
| Constructor | Can write constructors like any normal Java class; instance launch needs a suitable no-arg | Implicit class has only the default no-arg constructor |
| Inheritance/interfaces | Follows normal Java class rules | Cannot `extends`/`implements` on the implicit class |
| Default imports | `java.lang` (and normal Java imports), does **not** auto-import all of `java.base` | Implicitly has `java.base` module import, using many public types directly |
| Testing/reusability | Has class name and package; easy to organize unit tests | Suitable for single-file utility entry point; extract logic when growing |
| Launching | `java Greeter.java` or `javac` then `java Greeter` | `java HelloCompact.java`; can also be compiled directly |
| Recommendation | When clear structure is desired without static helpers | Demos, exercises, small utilities, proofs of concept |

A common point of confusion: **instance `main` does not mean compact source**, and **compact source does not force instance `main`** if it declares a suitable static launchable `main`. These are two independent changes within the same JEP.

## 6. Rules for Selecting main When Multiple Overloads Exist

Java 25 allows the same class to have both `main()` and `main(String[] args)`, since the two methods have different signatures. The launcher selects **the `String[]` variant first**, without considering static/instance to reverse that order.

~~~java
// WhichMain.java
class WhichMain {

    static void main() {
        IO.println("static main()");
    }

    void main(String[] args) {
        IO.println("instance main(String[])");
        IO.println("Số đối số: " + args.length);
    }
}
~~~

~~~bash
javac WhichMain.java
java WhichMain x y
~~~

Java 25 output:

~~~text
instance main(String[])
Số đối số: 2
~~~

If you change the code to keep only `static void main()`, the launcher calls that method. If only `void main()` exists, the launcher creates an instance and calls the instance method. Both `void main(String[] args)` and `void main(String... args)` have the same `String[]` parameter type; you cannot declare both methods as two distinct overloads.

**Do not rely on "static is always chosen first"** from old preview explanations; follow Java SE 25/JEP 512. In professional applications, there should be **one clear entry point** so readers and build tools do not have to guess.

### 6.1. Modern and Valid main Patterns

| Declaration inside class | Usable by Java 25 launcher? | When useful |
| --- | --- | --- |
| `public static void main(String[] args)` | Yes | Common, long-term compatibility with many toolchains |
| `static void main()` | Yes | Programs needing no arguments |
| `void main()` | Yes, requires valid instance | Utilities/testbeds with instance helpers |
| `protected void main(String[] args)` | Yes, requires valid instance | Special cases per access rules |
| `void main(String... args)` | Yes, requires valid instance | Equivalent to `String[]` parameter |
| `private void main()` | **No** | Insufficient access for launcher selection |
| `int main(String[] args)` | **No** | Wrong return type |
| `void main(List<String> args)` | **No** | Unsupported parameter type for launcher |

Permitted variants do not mean every older IDE, build plugin, or packaging tool handles them identically. Always test the **actual launch command** of the artifact, especially when moving from the source launcher to an executable JAR, native image, or framework bootstrap.

## 7. Command-Line Arguments with Instance main

Only `main(String[] args)` (or `String... args`) receives arguments forwarded by the launcher. If only `main()` is declared, command-line arguments are not provided to that method.

Compact source example reading inputs:

~~~java
// ValidateFiles.java
void main(String[] args) {
    if (args.length == 0) {
        IO.println("Cách dùng: java ValidateFiles.java <file>...");
        return;
    }

    for (String name : args) {
        Path file = Path.of(name);
        if (Files.isRegularFile(file)) {
            IO.println("OK: " + file.getFileName());
        } else {
            IO.println("Không tìm thấy file: " + file.getFileName());
        }
    }
}
~~~

~~~bash
java ValidateFiles.java config.yaml settings.properties
~~~

`Path` and `Files` belong to `java.nio.file`; they are accessible without ordinary imports **because compact files automatically import exported public types of `java.base`**. The same code in an explicit class typically requires:

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
~~~

Or in Java 25 you can use `import module java.base;` if that makes the source more readable.

**Input guarding:** always check `args.length` before reading `args[0]`, do not assume the user has permission to read the path, and do not print secrets or sensitive configuration content to the console. The example above prints only filenames, without reading or displaying file contents.

## 8. java.lang.IO and Imports in Java 25

Java 25 adds the **`java.lang.IO`** class with static methods:

| API | Function |
| --- | --- |
| `IO.println(Object)` | Print a value with a newline |
| `IO.println()` | Print a newline |
| `IO.print(Object)` | Print a value without an automatic newline |
| `IO.readln()` | Read a line from standard input |
| `IO.readln(String prompt)` | Print a prompt and read a line |

Interactive compact source file example:

~~~java
// AskName.java
void main() {
    String name = IO.readln("Tên của bạn: ");

    if (name == null || name.isBlank()) {
        IO.println("Không có tên hợp lệ.");
        return;
    }

    IO.println("Xin chào, " + name.strip() + "!");
}
~~~

~~~bash
java AskName.java
~~~

`IO` belongs to `java.lang`, so it can be used **in both explicit classes and compact source files** without importing the class. However, **`println(...)` is not automatically static-imported** in Java 25. Writing bare `println("hi")` will not work automatically unless you explicitly add:

~~~java
import static java.lang.IO.println;

void main() {
    println("Hợp lệ vì đã import static method.");
}
~~~

Note when reading input: `IO.readln` can return `null` at EOF, so check for it. According to the Java 25 Javadoc, `IO` uses `System.in`/`System.out`; avoid mixing `IO.readln` with other `System.in` reading mechanisms in the same process without controlling buffering, as behavior after `readln` reads data can be unspecified.

### 8.1. Automatic Imports Differ from Module Declarations

A compact source file implicitly has an effect equivalent to:

~~~java
import module java.base;
~~~

This lets you use `List`, `Map`, `LocalDate`, `Path`, `Files`, `Stream`, etc., without explicit imports. However, it **does not** automatically import dependencies outside `java.base` and **does not** turn the file into a Java module with `module-info.java`. Classes in `java.sql`, third-party libraries, or company APIs still need appropriate dependencies and configuration.

For explicit classes, `import module java.base;` is a **final JEP 511 feature in Java 25**, though it is not present automatically unless you write it. In long-lived library code, importing specific types can sometimes make intent clearer than importing an entire module.

## 9. Comparing a Practical Tool in Both Styles

Goal: a CLI accepting a list of environment names (mock data only), normalizing to lowercase, and printing the processed names. No filesystem, network, or secret configuration access is needed.

### 9.1. Compact Source File Version

~~~java
// NormalizeEnv.java
int total;

void printNormalized(String value) {
    String normalized = value.strip().toLowerCase(Locale.ROOT);
    total++;
    IO.println(total + ": " + normalized);
}

void main(String[] args) {
    if (args.length == 0) {
        IO.println("Usage: java NormalizeEnv.java DEV STAGING ...");
        return;
    }

    for (String environment : args) {
        printNormalized(environment);
    }
}
~~~

~~~bash
java NormalizeEnv.java DEV STAGING Production
~~~

Output:

~~~text
1: dev
2: staging
3: production
~~~

`Locale` belongs to `java.util` and is available automatically because the compact file implicitly imports `java.base`. `total` is an instance field of the implicitly declared class.

### 9.2. Explicit Class Version with Instance main

~~~java
// NormalizeEnvApp.java
import java.util.Locale;

public class NormalizeEnvApp {

    private int total;

    void main(String[] args) {
        if (args.length == 0) {
            IO.println("Usage: java NormalizeEnvApp.java DEV STAGING ...");
            return;
        }

        for (String environment : args) {
            printNormalized(environment);
        }
    }

    private void printNormalized(String value) {
        String normalized = value.strip().toLowerCase(Locale.ROOT);
        total++;
        IO.println(total + ": " + normalized);
    }
}
~~~

~~~bash
java NormalizeEnvApp.java DEV STAGING Production
~~~

The functionality is identical, but an explicit class can be placed into a named package, referenced from other classes, and easily organized across multiple files. As a CLI grows into a tool with libraries, multiple input formats, or complex tests, this is the right direction to scale.

## 10. Gradually Migrating from Compact Source to Explicit Class

There is no need to rewrite all logic as a program grows. Suppose you start with:

~~~java
// Welcome.java — compact source
String greeting(String name) {
    return "Xin chào, " + name;
}

void main(String[] args) {
    String name = args.length == 0 ? "bạn" : args[0];
    IO.println(greeting(name));
}
~~~

To convert into an explicit class, place the members inside a named class:

~~~java
// Welcome.java — explicit class
public class Welcome {

    String greeting(String name) {
        return "Xin chào, " + name;
    }

    void main(String[] args) {
        String name = args.length == 0 ? "bạn" : args[0];
        IO.println(greeting(name));
    }
}
~~~

What stays the same:

- `main(String[] args)` remains an instance method.
- `greeting` remains an instance helper; no need to convert it to static.
- `IO.println` still works because `java.lang` is implicitly imported in both forms.
- The source launcher `java Welcome.java` remains a simple way to run it.

What needs attention:

1. Class name and package become architectural decisions; if placed in `com.example`, update the source path and launch command.
2. `java.base` types outside `java.lang` that were auto-imported in the compact file **must be explicitly imported** or use `import module java.base;`.
3. Do not add a required-parameter constructor if you still want the launcher to invoke instance `main` by instantiating the object automatically.
4. When separating business logic from the CLI, you can use plain objects with constructor injection and keep a small entry point. With frameworks like Spring Boot, do not drop the existing entry point just to use instance `main`.

~~~mermaid
flowchart LR
    A["Compact source: one file, one task"] --> B["Need reuse / package / unit tests?"]
    B -->|"Yes"| C["Explicit class + instance main"]
    C --> D["Extract service / domain logic into classes with clear APIs"]
    B -->|"No"| E["Keep compact source, keep it simple"]
~~~

## 11. Source Launcher, Class Launcher, and Packaging

Three common ways:

~~~bash
# 1. Source-file mode: compile/verify during launch.
java Greeter.java

# 2. Compile first, then run the class on the classpath.
javac Greeter.java
java Greeter

# 3. Packaged application: actual execution is governed by build/manifest/framework.
java -jar app.jar
~~~

JDK 25 defines the new launch protocol, but some **plugins, packaged runners, and `main`-scanning tools** might not yet support every instance `main` variant. Test the actual CI/CD, IDE, and framework commands (especially when choosing the main class of an executable JAR), rather than extrapolating from `java Tool.java` working.

| Project | Option to consider | Reason |
| --- | --- | --- |
| Java 25 exercise | Compact source `void main()` | Reduces boilerplate, focuses on Java statements. |
| Small single-file ops script | Compact source `void main(String[] args)` | Accepts arguments, easy to test directly with `java File.java`. |
| Small CLI needing class/package | Explicit class + instance `main` | Can organize additional helpers and tests. |
| CLI with libraries, DI, multiple commands | Explicit class, framework entry point or static `main` if convenient | Clear dependencies and packaging. |
| Spring Boot service / large application | Keep framework-supported bootstrap | No automatic benefit from switching static `main` to instance `main`. |
| Published library | Do not treat `main` as library API | Prioritize public API, compatibility, and tests. |

If the build must support JDKs older than Java 25, continue using the older entry point per the declared compatibility level. Do not compile Java 25-style `void main()` and claim it runs on Java 21 without matching source/bytecode targets.

## 12. How to Test and Measure the Improvement

With `main`, the main testing goal is **program behavior**, not proving "fewer lines of code run faster."

### 12.1. Input Testing

For `ReportCli` or `NormalizeEnvApp`, test:

1. No args: prints usage, does not access `args[0]`.
2. One arg: prints the expected result.
3. Multiple args: preserves order, counts accurately.
4. Data containing whitespace: handled properly after `strip()` if required by business logic.
5. Business errors: returns helpful messages, does not print secrets.

### 12.2. Launch Protocol Testing

Test both commands on JDK 25:

~~~bash
java -version
javac ReportCli.java
java ReportCli alpha beta
java ReportCli.java alpha beta
~~~

Compare the output of both execution paths. No `--enable-preview` is needed for JEP 512 in Java 25. For an explicit class in a package, run with its fully qualified name and proper classpath; do not use the `.class` file path as the main class name.

### 12.3. Scalability Testing

If the program starts accumulating computational functions, extract logic into a class with easily testable methods. Example:

~~~java
// NameFormatter.java — standalone logic class, unit-testable
import java.util.Locale;

public final class NameFormatter {
    public String normalize(String input) {
        if (input == null) {
            throw new IllegalArgumentException("input required");
        }
        return input.strip().toLowerCase(Locale.ROOT);
    }
}
~~~

The entry point only coordinates input/output; the logic class receives dependencies and data explicitly. This is a more valuable design improvement than turning all code into one huge `main` just because a compact file can hold any member.

## 13. Common Errors and How to Fix Them

| Symptom | Cause | Fix for Java 25 |
| --- | --- | --- |
| `main method not found` or launch failure | `private main()`, wrong return type, wrong params, or no launchable method | Use `void main()` / `void main(String[])` with valid access. |
| Instance `main` exists, yet launcher cannot create object | Only parameterized constructors or inaccessible no-arg constructor | Provide a valid no-arg constructor, or switch bootstrap to static `main`. |
| Added `static main()` yet program still runs `main(String[])` | Launcher prioritizes the `String[]` method, even if instance | Keep a single entry point, or follow the selection rules accurately. |
| `cannot find symbol: println` | Confused with old preview that had implicit static import | Use `IO.println(...)` or `import static java.lang.IO.println;`. |
| `cannot find symbol: List/Path` after wrapping in a class | Explicit classes do not auto-import all exported `java.base` types | Use explicit imports or `import module java.base;` in JDK 25. |
| Cannot import compact class from another package | Implicitly declared class has no named API referencable from Java source | Convert to an explicit class with a package and public API. |
| `java Tool` runs wrong/missing class | Compiled to a different directory, wrong package, or confused launcher with source file | Check `javac -d out` and use `java -cp out package.Tool`; or `java Tool.java`. |
| `IO.readln()` causes null error after EOF | Did not check for `null` return | Handle EOF before calling `strip()`, `isBlank()`. |
| Code runs on Java 25 but fails on Java 21 | Feature finalized only in 25; higher bytecode or older Java lacks launch protocol | Choose the right minimum JDK, `--release`, and CI matrix; do not overstate compatibility. |
| Code runs in terminal yet IDE/build plugin reports missing main | Tool does not yet understand JEP 512 or launch config differs | Upgrade to a compatible toolchain, check actual launcher; keep static `main` temporarily if needed. |

**Do not "fix" this by adding `--enable-preview`** to a Java 25 project just to run instance `main` or compact source files. They are already final. That flag is for other features still in preview in that release and can unnecessarily complicate the pipeline.

## 14. Safe Choices for Modern Java Development

Practices worth keeping:

- **Use the new syntax when it genuinely reduces complexity:** `void main()` is useful for lessons, examples, and utilities; large production programs can continue using explicit entry points.
- **Do not equate the class name with the compact filename:** the implicit class is a compiler detail, not a library contract.
- **Do not assume the source launcher manages dependencies:** Maven/Gradle, module path, classpath, class loaders, and runtime packaging still require proper design if external libraries exist beyond the JDK.
- **Keep input/output safe:** do not print tokens or secrets; handle EOF, file paths, and command-line arguments safely.
- **Prefer testable code:** separate business logic from `main` once it grows beyond a tiny utility.
- **State the minimum Java version:** if documentation or artifacts require Java 25's instance `main`/`IO`, document Java 25 in run instructions.
- **Do not call static `main` "legacy that must be removed":** that style remains useful and is often the most compatible choice across diverse frameworks and toolchains.
- **Avoid using Java 21–24 preview syntax as standard documentation for 25:** especially regarding `java.lang.IO` and changed static import behavior.

### Short Decision Table

| Question | If the answer is… | Choose |
| --- | --- | --- |
| Single-file program, few dependencies, mostly learning/utility? | Yes | **Compact source + instance main** |
| Need clear package, class name, and unit tests? | Yes | **Explicit class + instance main** |
| Need constructor injection / complex runtime dependencies? | Yes | **Explicit class + static bootstrap or framework entry point** |
| Many consumers on JDK older than 25? | Yes | **Syntax/target compatible with minimum JDK** |
| Want to use `List`, `Path` in an explicit class? | Yes | **Explicit import or JEP 511 module import** |

## 15. Self-Assessment Practice Exercises

### Exercise A — Instance main in an Explicit Class

Create `WelcomeApp.java` with `public class WelcomeApp`, field `prefix`, helper `format(String name)`, and `void main(String[] args)`.

**Requirement:** run `java WelcomeApp.java Lan`, handle the no-args case, and produce `Xin chào, Lan`. Then run `javac WelcomeApp.java` and `java WelcomeApp Lan`; both paths must produce the same result.

### Exercise B — Compact Source and java.base Import

Create `DateSummary.java` without a class declaration. Use `LocalDate` and `List` to print today's date along with the next two days. Do not write explicit imports.

**Hint:**

~~~java
// DateSummary.java
void main() {
    LocalDate today = LocalDate.now();
    List<LocalDate> days =
            List.of(today, today.plusDays(1), today.plusDays(2));
    days.forEach(IO::println);
}
~~~

Explain why `List`/`LocalDate` can be used directly. Then wrap the code in an explicit class and add the appropriate imports.

### Exercise C — main Selection Order

Write an explicit class with `static void main()` and `void main(String[] args)`. Predict which method runs for `java ClassName x`, then verify by printing different messages in each method. Explain why the selection does not depend on which method is static.

### Exercise D — Turning a Utility into a Maintainable Program

Start from the compact file `NormalizeEnv.java` in section 9. As more requirements arrive (validating names, reading files, config errors):

1. Convert it into an explicit class with a package.
2. Extract normalization logic into `EnvironmentNormalizer` with standalone methods.
3. Write tests for empty input, uppercase, whitespace, and invalid characters.
4. Keep `main` handling only args and printing output.

**Completion criteria:** valid Java 25 syntax, accurate understanding of implicit/explicit classes, launch protocol, imports, no preview flags added, and a structure that scales as the program grows.

## 16. Checklist and Official References

Before choosing how to write `main` for a project:

- [ ] Confirm the **actual JDK is Java 25 or newer supporting the relevant features**, rather than inferring from `JAVA_HOME` in documentation.
- [ ] Choose an **explicit class** when class name, package, and extensible structure are needed; choose **compact source** when you truly want a single-file utility.
- [ ] Use `void main()` or `void main(String[] args)` properly; do not make it `private`.
- [ ] For instance `main` in a class, ensure an accessible no-arg constructor and valid state design.
- [ ] Remember `main(String[])` takes priority over `main()`, even when one method is static.
- [ ] In compact files, understand automatic `java.base` import and the unnamed package; do not build public APIs around the implicit class name.
- [ ] Use `IO.println` or explicit static imports, not old preview behavior.
- [ ] Test both the source launcher and the actual build/CI path; do not assume every plugin supports instance `main`.
- [ ] Move testable logic into separate methods/classes once scale exceeds a tiny script.

### Authoritative References

1. [OpenJDK — JEP 512: Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512): goals and final status in JDK 25.
2. [Oracle Java SE 25 — Compact Source Files and Instance main Methods](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html): compact source structure, `IO`, automatic imports, launch protocol, and evolving into classes.
3. [Java SE 25 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): changes in the final release, including the location of `java.lang.IO` and import rules.
4. [Java SE 25 — JLS, Implicitly Declared Classes](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html): semantics of implicitly declared classes.
5. [Java SE 25 — JLS, Execution](https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html): rules for selecting a launchable `main`.
6. [Java SE 25 — java.lang.IO API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/IO.html): `print`, `println`, `readln`, and notes on standard input.
7. [Java SE 25 — The java Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): source-file mode, classpath, and invoking the launcher.
8. [OpenJDK — JEP 511: Module Import Declarations](https://openjdk.org/jeps/511): how to use `import module java.base;` in source files with explicit classes.

**Conclusion:** With Java 25, the right choice is not "turn every `main` into an instance method," but knowing when you need a **named class** and when a **compact source file** is enough. Both can use the finalized instance `main`; the differences lie in program organization, reusability, imports, constructors, and distribution paths. Prefer the simplest approach that **remains easy to test and maintain** for your actual needs.
