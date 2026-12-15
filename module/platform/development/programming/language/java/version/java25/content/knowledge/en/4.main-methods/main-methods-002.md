# Writing Parameterless Instance main for Minimal Programs

To print a line of text in Java, learners previously had to write a class, declare `public static void main(String[] args)`, and only then begin their logic. In **Java 25**, small programs can start directly with a **parameterless instance `main`**:

```java
// File: Hello.java
void main() {
    IO.println("Xin chào từ Java 25!");
}
```

Run:

```bash
java Hello.java
```

Output:

```text
Xin chào từ Java 25!
```

This is not experimental syntax: **JEP 512 — Compact Source Files and Instance Main Methods has been finalized in Java 25**. This code does not require `--enable-preview`. It is a fitting improvement for writing single-file utilities, algorithm exercises, small console programs, and modern Java learning examples without having to create an enclosing wrapper class just to have a starting point.

This lesson belongs to the **Main Methods** chapter of the **JAVA_VERSION_JAVA25** module. The module focuses on Java 25 capabilities that remain useful, such as compact source files, module imports, flexible constructors, `ScopedValue`, KDF, AOT cache, and JFR. In this lesson, we dive specifically into how to write an **instance `void main()` without parameters**, how the Java launcher finds the entry point, how to expand small code, and the limitations to know when moving to large applications. The examples follow **official JDK 25 syntax** and do not use older preview variants that have changed.

## 1. Learning Outcomes

After completing this lesson, you will be able to:

1. Write and run a Java file with only `void main()`, without manually declaring a class.
2. Explain why that `main` is an **instance method** even though no `new` keyword appears in the source code.
3. Distinguish `void main()` from `static void main()` and `public static void main(String[] args)`.
4. Understand the conditions for a `main` method to be selected by the launcher, including when multiple overloads exist.
5. Use `IO.println(…)`, `IO.readln(…)`, and `java.base` classes in compact source files correctly according to Java 25.
6. Write small console programs with helper methods, fields, validation, and loops.
7. Recognize when to transition from a compact source file to a named class, packages, testing, and project structure.
8. Verify JDK versions, compiler targets, and common errors without confusing them with preview syntax from Java 21–24.

## 2. Prerequisites: Java 25 and JEP 512 Status

**JEP 512** finalizes two related but distinct capabilities:

- **Compact source files**: source files containing method/field declarations outside an explicitly named class. The compiler generates an **implicitly declared class** to hold those members.
- **Instance main methods**: a program can have a `main` method that is not `static`; the method need not be `public` and need not take a `String[]` parameter.

The first removes class boilerplate. The second relaxes the entry point rules. Both capabilities can be combined in `Hello.java`, but **instance `main` is not exclusive to compact source files**: an ordinary named class can also declare `void main()`.

Before trying it out, verify your tools:

```bash
java -version
javac -version
```

Ensure both the launcher and compiler used are compatible with JDK 25. If your terminal has multiple JDKs installed, `java` and `javac` may point to two different versions; check `JAVA_HOME`, `PATH`, and your IDE configuration.

| Question | On Java 25 |
|---|---|
| Status of compact source files and instance main | **Final**, not preview |
| Is `--enable-preview` needed to write `void main()`? | **No** |
| Are `public static` mandatory? | **No** for a launchable instance main |
| Is `String[] args` mandatory? | **No** |
| Can the source file be run directly? | **Yes**, using `java File.java` |
| Can it be compiled first and then run? | **Yes**, `javac File.java` and then run the generated class |
| Can Java 21 be used as the compiler target for this syntax? | **No**, because JEP 512 was finalized in Java 25 and is not part of stable Java 21 language syntax |

**Currency note:** some tutorials for Java 22–24 preview releases used `java.io.IO` and called `println(…)` directly. **Java 25 uses `java.lang.IO` and does not automatically static-import `IO` methods**. In new code, write `IO.println(…)`, `IO.readln(…)`, or static-import them explicitly.

## 3. First Minimal Program: Just `void main()`

Create a file named `Hello.java` with this exact content:

```java
void main() {
    IO.println("Học Java 25 qua một chương trình nhỏ.");
}
```

Run in the directory containing the file:

```bash
java Hello.java
```

Output:

```text
Học Java 25 qua một chương trình nhỏ.
```

You do not need to write:

- A `package` declaration, because this is a single-file program in the unnamed package.
- A `class Hello` declaration, because the compiler generates an implicit class.
- The `static` keyword, because `main` is permitted to be an instance method.
- The `String[] args` parameter, because the program does not need to read command-line arguments.
- The `public` keyword, because a method with package access (such as `void main()`) can also be an entry point.

**Simplicity does not mean abandoning Java:** methods, local variables, data types, expressions, `if`, `for`, exceptions, and other APIs remain ordinary Java.

### 3.1. The Semantic Structure Behind It

Conceptually, the compiler processes a compact source file in a manner equivalent to:

```java
// ILLUSTRATIVE MODEL, not the actual class content emitted by the compiler.
final class ImplicitClass {
    // The compiler provides a no-argument constructor.
    void main() {
        IO.println("Học Java 25 qua một chương trình nhỏ.");
    }
}
```

The Java launcher searches for a valid `main`. If the method is an instance method, the launcher **creates an instance using the no-argument constructor**, and then invokes `main()` on that instance.

This is only a mental model. **Do not assume the implicit class is named `ImplicitClass` or access the implicit class by name in Java code.** The compiler may use a filename-based name in bytecode, but the implicit class has no name that source code can reference directly.

## 4. Running Directly vs. Running After Compilation

For `Hello.java`, there are two valid workflows.

### 4.1. Source-File Mode: Shortest

```bash
java Hello.java
```

The launcher performs the necessary compilation step and runs the source file; you do not have to invoke `javac` manually. This is convenient for labs, scripts, and small programs.

### 4.2. Compiling First

```bash
javac Hello.java
java Hello
```

Under the Java 25 mechanism, the compiler generates a class file for the implicit class, with the class file name based on `Hello.java` in this example. The launcher can run the compiled class as shown above. However, **that name is a class file generation detail, not a class name you can use in source code to write `new Hello()`**.

| How to run | When to choose |
|---|---|
| `java Hello.java` | Quick single-file writing, demonstrations, testing algorithms |
| `javac Hello.java` then `java Hello` | Learning the compiler/runtime workflow or separating compile from run |
| Build via Maven/Gradle + named classes | Multi-file applications, tests, dependencies, and formal packaging |

Compact source files can be run with **JDK 25 without preview flags**. If using an IDE, select JDK 25 for the project and the appropriate module language level; not every older run configuration automatically recognizes files with an implicit class.

## 5. What Does Instance main Mean?

In Java, an **instance method** belongs to an object; a **static method** belongs to a class. Before Java 25, the entry point typically looked like:

```java
public class HelloTraditional {
    public static void main(String[] args) {
        System.out.println("Xin chào");
    }
}
```

In Java 25, even a named class can use:

```java
// File: HelloNamed.java
public class HelloNamed {

    void main() {
        IO.println("Xin chào từ instance main!");
    }
}
```

Run:

```bash
java HelloNamed.java
```

When the launcher selects an instance method, it creates an instance of `HelloNamed` using a suitable no-argument constructor and then invokes the method.

### 5.1. Distinguishing Four Common Forms

| Declaration | Is instance? | Accepts args? | Usable as main in Java 25? |
|---|---|---|---|
| `void main()` | Yes | No | Yes |
| `void main(String[] args)` | Yes | Yes | Yes |
| `static void main()` | No | No | Yes |
| `public static void main(String[] args)` | No | Yes | Yes |

To be selected by the launcher, the method must also **return `void`** and have an appropriate access level (`public`, `protected`, or package); `private void main()` is not a launchable `main` under Java 25 rules. The syntax `String... args` is equivalent to the `String[]` array parameter in this case.

**Conclusion:** the `static` keyword and the array parameter are no longer mandatory conditions for every Java entry point. However, the traditional `main` style remains valid and useful in structured applications, especially when toolchains or frameworks expect an explicit entry point class.

## 6. Why Can an Instance main Call Helper Methods Naturally?

A compact source file can contain file-level methods and fields. They become members of the implicit class and are **non-static** by default, so instance `main` calls them directly.

```java
// File: Greeting.java
String greeting = "Xin chào";

String compose(String name) {
    return greeting + ", " + name + "!";
}

void main() {
    IO.println(compose("Minh"));
    IO.println(compose("Lan"));
}
```

Run:

```bash
java Greeting.java
```

Output:

```text
Xin chào, Minh!
Xin chào, Lan!
```

From here, concepts can be taught in a logical order:

1. `main()` orchestrates the program.
2. Helper methods accept parameters and return values.
3. Fields hold the state of the instance.
4. When modeling multiple objects or multiple components is needed, transition to explicit classes, interfaces, and packages.

### 6.1. Not Everything at File Level Is a Global Variable

A field declared outside methods is a member of the implicit class:

```java
int total = 0;

void add(int value) {
    total += value;
}

void main() {
    add(10);
    add(5);
    IO.println(total); // 15
}
```

The variable `total` is an **instance field**, not a global variable shared across all processes. For minimal programs, this is easy to understand, but if an application begins accumulating significant state, keeping all state on the entry-point class becomes hard to test and maintain. At that point, separate classes with clear responsibilities should be extracted.

## 7. Why Is `IO.println(…)` the Correct Java 25 Syntax?

Java 25 provides `java.lang.IO` offering simple console operations:

| Method | Role |
|---|---|
| `IO.println(Object)` | Print a value followed by a newline |
| `IO.println()` | Print an empty line |
| `IO.print(Object)` | Print without a trailing newline |
| `IO.readln()` | Read a line from standard input |
| `IO.readln(String prompt)` | Display a prompt and read a line |

Example:

```java
void main() {
    IO.println("Bắt đầu");
    IO.print("Giá trị: ");
    IO.println(25);
    IO.println();
    IO.println("Kết thúc");
}
```

**Because `IO` belongs to the `java.lang` package**, you do not need `import java.lang.IO;`. However, `println` and `readln` are **static methods** of `IO`; final Java 25 **does not automatically static-import** them into every compact source file.

Writing the following will be invalid without a static import declaration or a method of the same name:

```java
void main() {
    println("Xin chào"); // No static import in this example.
}
```

There are two current ways:

```java
// Way 1: explicit, recommended for beginners
void main() {
    IO.println("Xin chào");
}
```

```java
// Way 2: only when you genuinely want to use static import
import static java.lang.IO.println;

void main() {
    println("Xin chào");
}
```

**Avoid copying Java 24 preview code** that uses `java.io.IO` or assumes `println(…)` is automatically static-imported. This lesson uses the final Java 25 standard.

### 7.1. When to Still Use `System.out.println(…)`?

`System.out.println(…)` remains valid Java and is not considered legacy simply because `IO.println(…)` appeared. You can continue using it when you need a `PrintStream`, output redirection, integration with existing tools, or to keep code compatible with older JDKs. `IO` is optimized for simple operations, not as an enterprise application logging/observability library.

## 8. Automatic Import of Packages Exported by `java.base`

A **compact source file** in Java 25 automatically has an effect like `import module java.base;` for public top-level types in packages exported by the `java.base` module. As a result, many familiar data types can be used without separate import statements:

```java
// File: ScoreSummary.java
void main() {
    List<Integer> scores = List.of(7, 9, 10, 8);

    int sum = scores.stream()
            .mapToInt(Integer::intValue)
            .sum();

    IO.println("Tổng điểm: " + sum);
    IO.println("Trung bình: " + (sum / (double) scores.size()));
}
```

Types like `List`, `Integer`, `Stream`, or `Map` are declared in packages belonging to `java.base`, so compact source files generally do not need traditional import lines for them. However:

- It does not mean **every** class in the JDK is automatically imported. Other modules, such as `java.sql`, are not automatically in scope simply because the application runs on Java 25.
- It does not mean every Java source file auto-imports all of `java.base`. This mechanism is for **compact source files**; explicitly named classes still need to import types from `java.util`, `java.time`, etc., following normal rules.
- It does not grant access to internal packages; module import applies only to exported packages.
- When a type name is ambiguous due to broad imports, specify an explicit import or use a fully qualified type.

**Connection to the JAVA_VERSION_JAVA25 module:** JEP 511 standardized module import declarations; JEP 512 leverages this mechanism to reduce boilerplate in compact sources. This is official syntax and requires no preview in Java 25.

## 9. What Does Having No Parameters Mean for Command-Line Arguments?

A program with `void main()` does not receive arguments from the launcher into the method. You can still run:

```bash
java Hello.java hello world
```

However, if the launcher selects **`void main()`**, those command-line arguments **are not passed as parameters to the method**, because the method declares no parameters. Do not write a program that requires a username or file path from the CLI while using a no-arg `main()` and expecting an `args` variable to exist automatically.

This example is wrong:

```java
void main() {
    IO.println(args[0]); // Variable args does not exist in scope.
}
```

If you want to receive arguments, you can switch to a parameterized instance `main`:

```java
// File: CliGreeting.java
void main(String[] args) {
    String name = args.length > 0 ? args[0] : "bạn";
    IO.println("Xin chào, " + name);
}
```

And run:

```bash
java CliGreeting.java Phuong
```

This lesson focuses on the no-arg `main`, so when writing an interactive program instead of accepting CLI arguments, the simple approach is to use `IO.readln(…)`.

**Selection rule:** no CLI input → `void main()` is very suitable; CLI input needed → `void main(String[] args)` or traditional `main` depending on architecture.

## 10. Entry Point Selection Rules When There Are Multiple `main` Overloads

The JDK 25 Java launcher selects from valid candidate methods according to these rules:

1. If there is a `main(String[] args)` (or `main(String... args)`) with `void` return type and suitable access level, **select the String array form**.
2. If that form is absent, select the parameterless `main()` with `void` return type.
3. If an **instance `main`** is selected, create an object using a suitable no-argument constructor, then invoke that method. If `static main` is selected, no instance creation is needed.
4. If no suitable candidate is found or the instance cannot be created when needed, launch fails.

For example, the following compact file declares two valid `main` methods:

```java
// File: WhichMain.java
void main() {
    IO.println("main không có tham số");
}

void main(String[] args) {
    IO.println("main có args: " + args.length);
}
```

Run:

```bash
java WhichMain.java a b
```

Output:

```text
main có args: 2
```

**The `String[]` form takes priority** regardless of whether the no-arg version is written first. This rule is important if a team adds an overload to extend a small program: do not assume the launcher automatically picks the overload "closest" to the number of command-line arguments.

### 10.1. Invalid Signatures

```java
// The following examples are NOT suitable launchable main methods:
int main() { return 0; }             // Wrong return type: must be void.
void main(int count) {}               // Wrong parameter form.
private void main() {}                // Private is insufficient access level.
```

These are **separate** examples of signatures that will not be selected, not one file you should combine and run. The `void main(int)` case can be a normal Java method, but the launcher does not use it as an entry point.

## 11. Instance main in Named Classes and the No-Argument Constructor

A compact source file has an implicit class generated with a default no-argument constructor. However, when placing an instance `main` in an **explicit class**, ensure the launcher can create an instance using a suitable no-argument constructor.

Valid example:

```java
// File: NamedProgram.java
public class NamedProgram {
    private final String label;

    NamedProgram() {
        label = "Java 25";
    }

    void main() {
        IO.println("Chạy " + label);
    }
}
```

Run:

```bash
java NamedProgram.java
```

A program may compile yet fail to launch as an instance `main` if the class only has constructors that require parameters:

```java
// Example class whose entry point design needs fixing:
class NeedsParameter {
    NeedsParameter(String name) {}

    void main() {
        IO.println("Không có no-arg constructor phù hợp");
    }
}
```

The Java launcher **cannot automatically know what to pass into `NeedsParameter(String)`**. If complex initialization is needed, it is common to keep an explicit entry point capable of constructing dependencies clearly; do not force every application into a no-arg instance `main`.

### 11.1. Instance main Does Not Replace Dependency Injection

For a Spring Boot application, the traditional `SpringApplication.run(App.class, args)` entry point method remains appropriate. JEP 512 does not automatically create an `ApplicationContext`, create Spring beans, or manage lifecycle.

```java
@SpringBootApplication
public class BusinessApplication {
    public static void main(String[] args) {
        SpringApplication.run(BusinessApplication.class, args);
    }
}
```

The snippet above omits Spring imports because it only illustrates structure. **There is no need to change an enterprise application's entry point just because Java 25 allows `void main()`.** Use the new feature when it makes programs shorter and easier to understand, not when it obscures necessary bootstrap/configuration.

## 12. Lab: Safe Input with `IO.readln(…)`

Create a program that prompts the user for a non-negative integer and displays its square.

```java
// File: Square.java
void main() {
    String input = IO.readln("Nhập số nguyên không âm: ");

    if (input == null) {
        IO.println("Không có dữ liệu đầu vào.");
        return;
    }

    try {
        int number = Integer.parseInt(input.strip());

        if (number < 0) {
            IO.println("Cần nhập số không âm.");
            return;
        }

        long square = (long) number * number;
        IO.println("Bình phương: " + square);
    } catch (NumberFormatException ex) {
        IO.println("Giá trị không phải số nguyên hợp lệ.");
    }
}
```

Run:

```bash
java Square.java
```

Sample interaction:

```text
Nhập số nguyên không âm: 12
Bình phương: 144
```

Explanation of important details:

- `IO.readln(…)` reads one line of input; if input ends (EOF), handle it rather than assuming a string is always returned.
- `strip()` removes leading/trailing whitespace according to Java semantics.
- `Integer.parseInt(…)` can throw `NumberFormatException`; do not let a lab program print a confusing stack trace for ordinary input errors.
- Use `(long) number * number` to avoid integer overflow in `int` multiplication for many large values.
- A no-arg `main()` can fully use `if`, `return`, `try/catch`, and ordinary Java APIs.

### 12.1. Version with a Helper Method

As logic grows, extract parsing/validation into a helper to avoid an overly long `main`:

```java
// File: AgeCheck.java
int parseAge(String text) {
    int age = Integer.parseInt(text.strip());

    if (age < 0 || age > 150) {
        throw new IllegalArgumentException("Tuổi ngoài phạm vi.");
    }

    return age;
}

void main() {
    String input = IO.readln("Tuổi của bạn: ");

    if (input == null) {
        IO.println("Không có dữ liệu.");
        return;
    }

    try {
        int age = parseAge(input);
        IO.println(age >= 18 ? "Đủ 18 tuổi" : "Chưa đủ 18 tuổi");
    } catch (IllegalArgumentException ex) {
        IO.println("Dữ liệu tuổi không hợp lệ.");
    }
}
```

**Java note:** `NumberFormatException` extends `IllegalArgumentException`, so a single `catch (IllegalArgumentException ex)` block handles both number-parsing errors and out-of-range age errors. Do not write a multi-catch containing two types with an inheritance relationship. Writing short programs must still obey Java's type rules.

## 13. Mini-Project: Single-File Statistics Calculator

A well-sized use case demonstrating the benefit of no-arg instance `main` is **reading multiple numbers, computing their sum and average**, using a helper method, a loop, and a collection.

```java
// File: NumberStats.java
List<Integer> numbers = new ArrayList<>();

void main() {
    IO.println("Nhập các số nguyên; để trống rồi Enter để kết thúc.");

    while (true) {
        String line = IO.readln("Số tiếp theo: ");

        if (line == null || line.isBlank()) {
            break;
        }

        try {
            numbers.add(Integer.parseInt(line.strip()));
        } catch (NumberFormatException ex) {
            IO.println("Bỏ qua giá trị không hợp lệ: " + line);
        }
    }

    showStatistics();
}

void showStatistics() {
    if (numbers.isEmpty()) {
        IO.println("Chưa có số liệu.");
        return;
    }

    long sum = numbers.stream()
            .mapToLong(Integer::longValue)
            .sum();

    double average = sum / (double) numbers.size();

    IO.println("Số lượng: " + numbers.size());
    IO.println("Tổng: " + sum);
    IO.println("Trung bình: " + "%.2f".formatted(average));
}
```

Run:

```bash
java NumberStats.java
```

A sample session:

```text
Nhập các số nguyên; để trống rồi Enter để kết thúc.
Số tiếp theo: 10
Số tiếp theo: 20
Số tiếp theo: abc
Bỏ qua giá trị không hợp lệ: abc
Số tiếp theo: 30
Số tiếp theo:
Số lượng: 3
Tổng: 60
Trung bình: 20.00
```

The program uses `List` and `ArrayList` without imports because compact source files automatically import public types from packages exported by `java.base`. The `numbers` state is a field of the implicit class, so the `showStatistics()` helper can access it.

### 13.1. What This Program Intentionally Does Not Do

- Does not persist data to a database.
- Does not support configuration files, authorization, or complex data validation.
- Does not separate domain models/services/repositories into modules.
- Is not designed for concurrent access by multiple users.

Those limitations **are not bugs**: compact source files are suitable for small programs. When requirements change, evaluate the architecture instead of continuing to cram every responsibility into a single file.

## 14. Transitioning from Compact Source to a Named Class

When a program needs a stable API, unit tests, multiple files, dependency management, or a packaged entry point, transition gradually to an explicit class.

Initially:

```java
// File: Welcome.java (compact source)
String format(String name) {
    return "Chào " + name;
}

void main() {
    IO.println(format("Java"));
}
```

This can be converted to:

```java
// File: WelcomeApp.java
public class WelcomeApp {

    String format(String name) {
        return "Chào " + name;
    }

    void main() {
        IO.println(format("Java"));
    }
}
```

At this point, it can be compiled and run using the named class:

```bash
javac WelcomeApp.java
java WelcomeApp
```

**Benefits:** a named class can be referenced from other classes, placed in a package, define a public API, organize source sets, and be tested. The `main()` method can still be kept as an instance method in Java 25 if that is the right choice.

A further step is separating logic from the entry point:

```java
// File: GreetingFormatter.java
public class GreetingFormatter {
    public String format(String name) {
        return "Chào " + name;
    }
}
```

```java
// File: WelcomeApp.java
public class WelcomeApp {
    void main() {
        GreetingFormatter formatter = new GreetingFormatter();
        IO.println(formatter.format("Java"));
    }
}
```

At this level, the project may need multi-file compilation and package organization. JEP 512 helps **grow from a small program to a large program**, rather than forcing every application to stay in single-file code.

## 15. Compatibility with Java Versions and Build Tools

### 15.1. A Java 25 Runtime Does Not Imply Source Target 25

A system may have JDK 25 installed to run applications while still using `--release 21` during builds to preserve compatibility with older JVMs. In that case, Java 25 source features such as compact source files and the new instance `main` forms **are not part of the release 21 syntax set**.

Example compiling for Java 25:

```bash
javac --release 25 Hello.java
```

If IDE/Maven/Gradle tooling is still configured with Java 21 source level, file-level `void main()` code will not be accepted by the compiler under final Java 21 rules. Do not use JDK 25's `--enable-preview` as a way to "backport" new features onto older runtimes.

### 15.2. Maintaining Multi-Version Code

| Situation | Choice |
|---|---|
| Lesson/lab running JDK 25 | Compact source + `void main()` |
| Single-file CLI supporting only JDK 25+ | Compact source is suitable |
| Library that must run on Java 17/21 | Use syntax/source target compatible with that release |
| Multi-module Spring Boot project | Keep explicit entry point and build layout |
| Toolchain does not yet support Java 25 syntax | Upgrade compiler/IDE/plugins before adopting |
| Script requiring command-line arguments | `void main(String[] args)` or traditional `main` |

**Principle:** you can upgrade the runtime to benefit from JVM improvements without rewriting source code yet. Only change the language level after the entire build pipeline, CI, tests, and target runtime environments support the appropriate JDK.

## 16. Reading and Fixing Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Compiler error on `void main()` outside a class | Using an older JDK/source level | Check `java -version`, `javac -version`, `--release` |
| Using `println("x")` does not compile | Missing static import unlike old preview | Use `IO.println("x")` |
| `import java.io.IO` fails to compile in JDK 25 | Following an old preview tutorial | Use `java.lang.IO`, no import needed |
| `args` is undefined | No-arg `main` does not declare `args` | Switch to `void main(String[] args)` if needed |
| Program has two `main` overloads and runs the "wrong" one | Launcher prioritizes the `String[]` form | Review entry point selection rules |
| `private void main()` does not launch | Invalid access level | Use appropriate package/protected/public access |
| Class with instance `main` fails to run | No accessible no-arg constructor | Add a suitable constructor or use static `main` |
| `List` in a named class is unrecognized | Auto-import of `java.base` is only for compact source | Add `import java.util.List;` or `import module java.base;` |
| `IO.readln()` returns unexpected result | EOF, encoding, or invalid input | Check for null/blank and terminal conditions |
| IDE won't allow running a compact file | Old SDK/language level or run configuration | Select JDK 25 and the appropriate source file launcher |
| Running class name from source mode causes an error | Wrong command target | `java File.java` or compile then `java ClassName` |
| Compiles on Java 25 but fails on runtime 21 | Newer class file/source API | Deploy JDK 25 runtime or use an older target |

### 16.1. Terminal Investigation Checklist

```bash
java -version
javac -version

# Run the source file directly:
java Hello.java

# Or compile and then run:
javac --release 25 Hello.java
java Hello
```

Do not conflate `java Hello.java` with `java Hello`. The first runs the source file; the second runs a compiled class present on the classpath. With package and module names in larger applications, launching also depends on runtime configuration.

## 17. When Should You Use a No-Arg Instance main?

| Need | Is no-arg instance `main()` suitable? | Reason |
|---|---|---|
| Printing output for basic Java exercises | **Very suitable** | Minimal boilerplate, focus on algorithms |
| Program prompting the user for a few values | **Suitable** | Uses `IO.readln(…)`, `IO.println(…)` |
| Mini CLI not needing command-line options | **Suitable** | Does not need `String[] args` |
| CLI needing many flags/positional arguments | **Reconsider** | The `String[] args` form is clearer |
| Tool for testing a Java 25 API | **Suitable** | Single file, no need to create a project |
| Library with public API, multiple classes | **Not the primary choice** | Needs named classes/packages/modules |
| Spring Boot / enterprise service | **Usually no need to change** | Bootstrap, DI, config, and build packaging |
| Program requiring Java 17/21 compatibility | **Incompatible with final Java 25 syntax** | Older source targets do not support it |
| System needing serious logging, JFR, AOT, security | **Depends on architecture** | A short `main` does not replace foundational components |

**Emphasis:** No-arg instance `main` simplifies getting started; it does not mean every modern Java application should abandon `public static void main(String[] args)`.

## 18. Reinforcement Exercises

**Exercise 1 — Hello Java 25:** Write `Hello.java` with only `void main()` and `IO.println(…)`. Run it via source mode and via the compile-then-run workflow. Confirm no preview flag is needed.

**Exercise 2 — Helper method:** Create `formatPrice(long amount)` and call it from `main()`. Explain why the method does not need `static`.

**Exercise 3 — Input validation:** Use `IO.readln(…)` to read a non-negative radius, calculate the circle's area, and catch invalid number errors. Handle the EOF case.

**Exercise 4 — Command-line arguments:** Declare both `void main()` and `void main(String[] args)` in the same compact source file. Invoke it with two arguments; predict which method runs, then verify via output.

**Exercise 5 — Named class:** Convert a compact source into `public class StudentTool { void main() { … } }`. Run it with `java StudentTool.java` and explain where the instance is created.

**Exercise 6 — Auto import:** Write a compact source using `List`, `Map`, and `Collectors` without declaring imports, then move the content into a named class. Identify which imports need to be added.

**Exercise 7 — Prioritizing compatibility:** A team has a JDK 25 runtime but must ship a library that runs on Java 21. Propose which source target should be kept and why Java 25 syntax should not be applied to that library module.

**Exercise 8 — Fixing an incorrect example:** Look at the following source and fix both the `IO` error and the `args` error:

```java
import java.io.IO;

void main() {
    println(args[0]);
}
```

One option if command-line arguments are **not needed**:

```java
void main() {
    IO.println("Không cần args, không cần import IO.");
}
```

One option if command-line arguments **are needed**:

```java
void main(String[] args) {
    IO.println(args.length > 0 ? args[0] : "Chưa có tham số");
}
```

## 19. Completion Checklist

- [ ] Can run `java Hello.java` with JDK 25.
- [ ] Understands that `void main()` is an instance method needing no arguments.
- [ ] Distinguishes a compact source file from a named class containing an instance `main`.
- [ ] Knows the launcher creates an instance when selecting an instance `main`.
- [ ] Understands the priority rule of `main(String[] args)` over `main()`.
- [ ] Does not attempt to launch a `private main` or a method returning `int`.
- [ ] Knows an instance `main` in a named class needs a suitable no-arg constructor.
- [ ] Uses `IO.println(…)` / `IO.readln(…)` according to final Java 25.
- [ ] Does not copy automatic static-import of `java.io.IO` methods from old previews.
- [ ] Understands that auto-importing `java.base` applies only under compact source rules.
- [ ] Handles null, invalid data, and numeric overflow in input exercises.
- [ ] Chooses the right entry point if command-line arguments are required.
- [ ] Knows when to transition to a named class and explicit project structure.
- [ ] Checks compiler JDK, runtime JDK, and source/target release to avoid compatibility issues.
- [ ] Does not use `--enable-preview` for final JEP 512 features in JDK 25.

## Official References

- [JEP 512 — Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512) — design and final status in JDK 25.
- [Oracle Java 25 — Compact Source Files and Instance main Methods](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html) — creating compact sources, `main` selection mechanism, running source files, and examples.
- [Java 25 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html) — changes compared to earlier previews.
- [Java SE 25 API — `java.lang.IO`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/IO.html) — console methods effective in the final release.
- [JEP 511 — Module Import Declarations](https://openjdk.org/jeps/511) — how to import public types exported by a module.
- [Java SE 25 — `java` launcher](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html) — source-file mode and launcher options.

## Conclusion

**Writing parameterless `void main()` is an official, useful capability in Java 25.** It helps simple programs focus on logic instead of boilerplate: just one `.java` file, an instance `main`, and calls to `IO.println(…)` or `IO.readln(…)` when needed. The compiler generates an implicit class, and the launcher creates an instance and invokes `main`; as the program grows, you can gradually transition to named classes, packages, and build tools without discarding the Java knowledge you have learned.

In practice, remember the **main selection rules, command-line argument limitations, JDK 25 imports, and source-level compatibility**. Do not chase old preview examples or replace stable enterprise entry points just for shorter syntax. The greatest benefit of a no-arg instance `main` is helping learners and authors of small tools get straight to the point in a modern, full-featured, and supported Java language.
