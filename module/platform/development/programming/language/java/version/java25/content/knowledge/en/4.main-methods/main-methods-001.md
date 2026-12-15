# Accepted Forms of the main Method in Java 25

## 1. Context: main No Longer Has Only One Way to Be Written

This lesson belongs to the **Main Methods** chapter of the **JAVA_VERSION_JAVA25** module. Java 25 expands how a Java program can be started under **JEP 512 — Compact Source Files and Instance Main Methods**, which has become an **official** feature of Java SE 25. This aligns with learning Java 25 for modern development: you can write concise source programs, use module imports, flexible constructors, `ScopedValue`, and new APIs while still keeping the ability to evolve gradually into a large application structure.

For many years, a program was introduced as follows:

~~~java
public class Hello {
    public static void main(String[] args) {
        System.out.println("Hello, Java!");
    }
}
~~~

This **remains a valid and appropriate way to write** in Java 25, especially for applications or frameworks that need an explicit startup entry point. However, starting in JDK 25, a small program can also be written as:

~~~java
// Hello.java — compact source file, no explicit class declaration
void main() {
    IO.println("Hello, Java 25!");
}
~~~

Run:

~~~bash
java Hello.java
~~~

Both are standard Java 25. **Do not add `--enable-preview`:** JEP 512 completed the preview process in Java 25. Articles stating that `void main()` or compact source files "only run when preview is enabled" reflect earlier Java releases and are no longer true for JDK 25.

### Learning Objectives

After this lesson, you will know how to:

1. Accurately identify a **candidate main method** according to the Java Language Specification 25.
2. List the 12 valid forms of `main` across three dimensions: access modifier, `static`/instance, and parameter list.
3. Understand that `String[]` and `String...` are the same parameter type in a method signature.
4. Predict which `main` is selected by the launcher when a class has multiple overloads.
5. Know when the JVM needs to create an object, and why an instance `main` depends on an accessible no-argument constructor.
6. Distinguish between an explicit class and a compact source file; test running both forms without using preview.
7. Avoid errors related to return types, `private`, constructors, compiler/runtime versions, and build tools.

Primary reference documents: **Java Language Specification (JLS) 25, §12.1.4** and **JEP 512**.

## 2. Official Rules: What Makes a Candidate main?

According to JLS 25 §12.1.4, a method declared in or inherited by the launched class is a **candidate `main`** when it satisfies all of the following conditions:

- The method name is **`main`** (case-sensitive).
- The return type is **`void`**.
- The access level is **`public`**, **`protected`**, or **package-private** (no modifier written). **`private` is not accepted** as an entry point.
- It has **no parameters**, or **exactly one parameter of type `String[]`**; the `String...` form is equivalent to `String[]`.
- It can be a **`static`** or **instance** method, i.e., without `static`.
- It can declare `throws` like a normal Java method.

These conditions describe a **candidate**. For an **instance main** to actually launch, the JVM must also be able to create an instance of the initial class using a suitable no-argument constructor. If the class cannot be instantiated with an appropriate no-argument constructor, launching will fail even if the method signature is valid.

**Decision table:**

| Factor | Accepted in Java 25 | Invalid as an entry point |
| --- | --- | --- |
| Name | `main` | `Main`, `MAIN`, `start` |
| Return type | `void` | `int`, `String`, `boolean`, `void[]` |
| Access | `public`, `protected`, no modifier | `private` |
| Method kind | `static` or instance | No matching executable `main` |
| Parameters | No parameters, `String[]`, `String...` | `String`, `Object[]`, `int[]`, two parameters |
| Exception | With or without `throws` | No special restriction merely because of `throws` |
| Running instance `main` | Class can be created with a suitable no-arg constructor | Only parameterized constructors or an inaccessible no-arg constructor |

**Do not confuse:** a `private void main()` method can still compile as an ordinary member method, but it **will not be selected by the launcher** as a starting point if no other suitable candidate exists.

## 3. The Twelve Primary Forms of main

There are three access levels accepted by the launcher, two `static`/instance choices, and two parameter forms (one `String[]` or no parameters):

\[
3 \times 2 \times 2 = 12
\]

| # | `main` declaration | Access | Static/instance | Parameters |
| ---: | --- | --- | --- | --- |
| 1 | `public static void main(String[] args)` | public | static | String array |
| 2 | `protected static void main(String[] args)` | protected | static | String array |
| 3 | `static void main(String[] args)` | package-private | static | String array |
| 4 | `public void main(String[] args)` | public | instance | String array |
| 5 | `protected void main(String[] args)` | protected | instance | String array |
| 6 | `void main(String[] args)` | package-private | instance | String array |
| 7 | `public static void main()` | public | static | none |
| 8 | `protected static void main()` | protected | static | none |
| 9 | `static void main()` | package-private | static | none |
| 10 | `public void main()` | public | instance | none |
| 11 | `protected void main()` | protected | instance | none |
| 12 | `void main()` | package-private | instance | none |

The rows are **separate examples**, not 12 methods that need to be written simultaneously in one class.

When replacing `String[]` with `String...` for the 6 rows with parameters, there are **18 syntactic forms** if the two parameter syntaxes are counted separately. However, the number of distinct Java signatures remains 12, because the array `String[]` and varargs `String...` compile to the same parameter type. JLS 25 also notes this way of counting.

### 3.1. How Are String[] and String... Related?

These are two ways of writing the exact same signature:

~~~java
public static void main(String[] args) {
    System.out.println(args.length);
}
~~~

~~~java
public static void main(String... args) {
    System.out.println(args.length);
}
~~~

Each snippet above is valid **when used alone**. Placing both in the same class will cause a duplicate signature error:

~~~java
// Does not compile: main(String[]) and main(String...) have the same signature.
class DuplicateSignature {
    static void main(String[] args) { }
    static void main(String... args) { }
}
~~~

Regardless of whether `String[]` or `String...` is used, the argument passed by the launcher is a **String array** containing the command-line arguments.

### 3.2. There Is No main with a Single String

`main(String value)` does **not** receive a string automatically joined from arguments by the launcher. The launcher only recognizes a single parameter of type **String array** or no parameters:

~~~java
// Compiles, but is NOT eligible as an entry point:
class WrongParameter {
    static void main(String name) {
        System.out.println(name);
    }
}
~~~

If you run the class above as an application, the launcher will report that no suitable `main` method was found. That code can still be called by another Java method, but it is not an entry point under the launch protocol.

## 4. Runnable Examples: static main with and without args

### 4.1. The Traditional Form Remains a Good Choice

Create the file `GreetingApp.java`:

~~~java
public class GreetingApp {

    public static void main(String[] args) {
        String name = args.length > 0 ? args[0] : "mọi người";
        System.out.println("Xin chào " + name);
    }
}
~~~

Compile/run with JDK 25:

~~~bash
javac --release 25 GreetingApp.java
java GreetingApp Mai
~~~

Output:

~~~text
Xin chào Mai
~~~

`public static void main(String[] args)` continues to be suitable for large applications, such as Spring Boot bootstrap classes and tools that need an explicit entry point interface. **Do not consider this style legacy or obsolete.**

### 4.2. Static main Without Parameters

Create the file `StaticNoArgs.java`:

~~~java
class StaticNoArgs {

    static void main() {
        IO.println("Static main không có tham số");
    }
}
~~~

Run:

~~~bash
javac --release 25 StaticNoArgs.java
java StaticNoArgs
~~~

No `public`, no `String[] args`, and no `--enable-preview` are required. This is an **explicitly declared class**, distinct from a compact source file.

If you run `java StaticNoArgs mot hai`, the launcher selects `main()` and does not pass those arguments as method parameters because the signature declares no parameters. If the program needs to read command-line arguments, use the `main(String[] args)` form.

### 4.3. Protected static main and varargs

Create `ProtectedArgs.java`:

~~~java
class ProtectedArgs {

    protected static void main(String... names) {
        for (String name : names) {
            IO.println("Hello " + name);
        }
    }
}
~~~

~~~bash
javac --release 25 ProtectedArgs.java
java ProtectedArgs An Binh
~~~

Output:

~~~text
Hello An
Hello Binh
~~~

The `protected` modifier is still valid; varargs is an alternative syntax for `String[]`. You do not need to make the class `public` for the Java 25 launcher to launch it by name.

## 5. Runnable Examples: instance main

An instance `main` does not have `static`, so it can directly use **instance fields** and **instance methods**. When this form is selected, the launcher creates an object first and then invokes `main` on that object.

### 5.1. Instance main Without Parameters

Create `InstanceHello.java`:

~~~java
class InstanceHello {
    private final String greeting = "Chào từ object";

    void main() {
        IO.println(greeting);
        printStatus();
    }

    void printStatus() {
        IO.println("main() đang chạy trên một instance");
    }
}
~~~

~~~bash
javac --release 25 InstanceHello.java
java InstanceHello
~~~

Output:

~~~text
Chào từ object
main() đang chạy trên một instance
~~~

With an instance method, you do not have to turn every helper into `static` just because it is called from `main`. This is a clear benefit when writing small programs or object-oriented demos.

### 5.2. Instance main with String[] and a Constructor

Create `InstanceArgs.java`:

~~~java
class InstanceArgs {
    private final String prefix;

    // No-argument constructor, not private.
    InstanceArgs() {
        this.prefix = "Đối số: ";
    }

    void main(String[] args) {
        for (String arg : args) {
            IO.println(prefix + arg);
        }
    }
}
~~~

Run:

~~~bash
javac --release 25 InstanceArgs.java
java InstanceArgs one two
~~~

Output:

~~~text
Đối số: one
Đối số: two
~~~

Conceptual sequence:

~~~mermaid
sequenceDiagram
    participant U as Command Runner
    participant L as java launcher / JVM
    participant C as Class InstanceArgs
    participant O as InstanceArgs object

    U->>L: java InstanceArgs one two
    L->>C: Find candidate main(String[])
    L->>O: Invoke no-argument constructor
    L->>O: main(new String[]{"one", "two"})
    O-->>U: Print arguments
~~~

Note that this is an illustrative diagram; class loading, linking, and initialization occur according to JVM/JLS rules.

### 5.3. How Does the Constructor Affect This?

A **static `main`** candidate does not require creating an object. An **instance `main`** candidate requires the JVM to create an instance of the initial class using an accessible no-argument constructor under the Java 25 launch protocol.

Example that fails to run as an entry point:

~~~java
class MissingNoArgs {
    private final String name;

    MissingNoArgs(String name) {
        this.name = name;
    }

    void main() {
        IO.println(name);
    }
}
~~~

This class compiles, but launching with `java MissingNoArgs` will fail because there is **no no-argument constructor** to create the object before calling `main`. Fix this by adding an appropriate no-argument constructor, or switching to a valid static `main` method if object creation is unnecessary.

Similarly, a **private** no-argument constructor is not a safe choice for the Java 25 launch protocol. Use `public`, `protected`, or package-private for the constructor of an instance-entry-point class.

## 6. Which Method Does the Launcher Choose When There Are Multiple main Methods?

This is the easiest point to misunderstand when learning Java 25 syntax.

According to **JLS 25 §12.1.4**, the launcher evaluates candidates by **parameter count and parameter type** first:

1. If there is a `main(String[] args)` candidate — including `main(String... args)` — select **the form with one String array**.
2. If that form does not exist, look for a `main()` candidate **with no parameters**.
3. **After selection**, if the method is static, invoke it directly; if it is an instance method, create an object and invoke it.

**There is no rule that "static always takes precedence over instance."** For example, when a class has `static main()` and `instance main(String[])`, the launcher selects **instance `main(String[])`** because the parameterized form takes priority.

### 6.1. Example Distinguishing Priority Order

Create `Priority.java`:

~~~java
class Priority {

    static void main() {
        IO.println("STATIC_NO_ARGS");
    }

    void main(String[] args) {
        IO.println("INSTANCE_WITH_ARGS");
        IO.println("Số đối số = " + args.length);
    }
}
~~~

Run:

~~~bash
javac --release 25 Priority.java
java Priority red blue
~~~

Output:

~~~text
INSTANCE_WITH_ARGS
Số đối số = 2
~~~

If you mistakenly assume the launcher always prioritizes static methods, you will predict incorrectly. The example above is a direct test of the new method selection rules in Java 25.

### 6.2. Two Static Overloads

~~~java
class BothStatic {

    static void main() {
        IO.println("Không args");
    }

    static void main(String[] args) {
        IO.println("Có args: " + args.length);
    }
}
~~~

`java BothStatic` invokes `main(String[])` and prints `Có args: 0`. Having two overloads is not a compile error. Having **at least one candidate** is the condition for finding an entry point; if both exist, the launcher prioritizes `String[]`.

### 6.3. Two Instance Overloads

~~~java
class BothInstance {

    void main() {
        IO.println("Không args");
    }

    void main(String[] args) {
        IO.println("Có args: " + args.length);
    }
}
~~~

`java BothInstance xanh` invokes `main(String[])`, producing `Có args: 1`.

### 6.4. Why Can't Static and Instance main Have the Same Signature?

Java does not allow a class to declare two methods with the **same name and same parameter types** that differ only in `static` or return type:

~~~java
// Does not compile:
class IllegalOverload {
    static void main(String[] args) { }
    void main(String[] args) { }
}
~~~

Similarly, `String[]` and `String...` produce the same signature. The choice between static and instance applies **after a candidate has been found by signature**; there are never two methods with the same signature for the launcher to hesitate between.

### 6.5. Behavior Prediction Table

| Methods present in the class | Launcher selects | Notes |
| --- | --- | --- |
| Only `public static void main(String[] a)` | That exact method | Traditional form |
| Only `static void main()` | Static without parameters | Accepted in Java 25 |
| Only `void main(String[] a)` | Instance with parameters | Requires no-arg constructor |
| Only `void main()` | Instance without parameters | Requires no-arg constructor |
| `static main()` + `void main(String[] a)` | **Instance with parameters** | `String[]` takes priority over `()` |
| `static main(String[] a)` + `void main()` | **Static with parameters** | `String[]` takes priority |
| `static main(String[] a)` + `static main()` | **Static with parameters** | Two valid overloads |
| `void main(String[] a)` + `void main()` | **Instance with parameters** | Two valid overloads |
| Only `private static void main(String[] a)` | No candidate | Private is excluded |
| Only `static int main(String[] a)` | No candidate | Wrong return type |

## 7. Compact Source Files and Instance main Are Two Separate Concepts

Java 25 allows writing a **compact source file**: source code consisting of field/method declarations not enclosed in an explicit `class` declaration. The compiler generates an **implicitly declared class** for that file.

Create `Welcome.java`:

~~~java
String greeting = "Xin chào";

void main(String[] args) {
    String name = args.length > 0 ? args[0] : "Java 25";
    IO.println(greeting + ", " + name + "!");
}
~~~

Run directly:

~~~bash
java Welcome.java Lan
~~~

Output:

~~~text
Xin chào, Lan!
~~~

Or compile and then run:

~~~bash
javac --release 25 Welcome.java
java Welcome Lan
~~~

**This is still official Java 25, not a scripting language or separate dialect.** The difference is that the class is declared **implicitly** instead of you writing `class Welcome`.

### 7.1. Key Characteristics to Remember

- An implicitly declared class is a **final top-level class** in the **unnamed package**, belonging to the unnamed module.
- It implicitly extends `Object`, implements no interfaces, has a default no-argument constructor, and cannot declare another constructor in the normal way.
- Fields/methods written at the file level become members of the implicit class; methods without `static` are instance methods.
- A compact source file must have a launchable `main` candidate; this is checked by the compiler.
- The implicit class type has no name that can be referenced explicitly from other Java code. The class file name chosen by the compiler may be based on the filename for the launcher to run, but it does not become an API for other modules to import.
- A compact source file **automatically** imports public types in packages exported by `java.base`, equivalent to `import module java.base;`. This is a convenience feature; it does not mean every JDK module outside `java.base` is imported.
- The static methods of `java.lang.IO` **are not implicitly static-imported**. Write `IO.println(...)` or use an explicit static import.

**Do not confuse:** an instance `main` can also reside in an **explicit class** such as `InstanceHello` in section 5. Using an instance `main` does not require converting the file into a compact source file.

### 7.2. Using java.lang.IO Correctly in Java 25

`java.lang.IO` provides basic I/O methods, for example:

~~~java
void main() {
    String name = IO.readln("Tên của bạn: ");
    IO.println("Xin chào, " + name);
}
~~~

`java.lang.IO` can also be used in explicit classes because `java.lang` is an automatically imported package; the `println` **method**, however, is not automatically imported. Therefore, older examples writing bare `println("Hello")` in a compact source file may no longer be valid in Java 25 unless an appropriate `import static` declaration is present.

### 7.3. Migrating from Compact to an Explicit Class

As a program grows, you can add a class to express its structure clearly:

From `Tiny.java`:

~~~java
String message = "Hello";
void main() {
    IO.println(message);
}
~~~

Migrate to `Tiny.java`:

~~~java
class Tiny {

    private final String message = "Hello";

    void main() {
        IO.println(message);
    }
}
~~~

The behavior is identical; the code organization is clearer. When you start using `package`, building multi-module applications, using frameworks that scan classes, and producing complex build artifacts, an **explicit class with a clear entry point** is usually easier to manage.

## 8. Is an Inherited main Accepted?

JLS 25 allows a candidate `main` to be **declared or inherited** by the initial class. This is a useful detail for reading and understanding code, though you do not need to deliberately use inheritance as the primary entry point design.

Example:

~~~java
class Parent {
    public static void main(String[] args) {
        IO.println("Được kế thừa từ Parent");
    }
}

class Child extends Parent {
}
~~~

Once compiled, `java Child` can invoke the `main(String[])` candidate inherited from `Parent`.

A **`default` method `main()`** in an interface can also be inherited by an implementing class:

~~~java
interface Entry {
    default void main() {
        IO.println("Default main trong interface");
    }
}

class DefaultEntry implements Entry {
}
~~~

`java DefaultEntry` can run via the inherited instance `main()`, provided the launched class has a suitable no-argument constructor. An interface itself cannot be instantiated as a class instance, so it is necessary to distinguish a **candidate method** from concrete executability.

**Design recommendation:** in large programs, declaring an explicit entry point in the launcher class is easier to read and less surprising than relying on a `main` inherited from a superclass/interface.

## 9. Invalid or Easily Confused Cases

A Java class can compile even without an entry point. **Successful compilation does not mean the launcher will find a valid `main`**.

| Code in class | Compiles? | Runs as entry point? | Reason |
| --- | --- | --- | --- |
| `private static void main(String[] a) {}` | Yes | No | `private` is not a candidate |
| `static int main(String[] a) { return 0; }` | Yes | No | Return type is not `void` |
| `static void Main(String[] a) {}` | Yes | No | Java is case-sensitive |
| `static void main(String a) {}` | Yes | No | `String` is not `String[]` |
| `void main(int[] numbers) {}` | Yes | No | Wrong parameter type |
| `void main(String[] a, int n) {}` | Yes | No | Has two parameters |
| `static void main(String... a) {}` | Yes | Yes | Varargs is `String[]` |
| `protected void main() {}` | Yes | Yes, if instantiable | Valid access |
| `void main() throws Exception {}` | Yes | Yes, if instantiable | `throws` does not disqualify candidate |
| `void main() {}` in a class with only a one-parameter constructor | Yes | No | Cannot instantiate with a no-arg constructor |
| `static main(String[])` and `instance main(String[])` in the same class | No | No | Duplicate Java signature |

You should not treat warnings in pre-JDK 25 documentation saying "Java **strictly requires** `public static void main(String[] args)`" as the current rule for Java 25. Still, the traditional signature remains completely valid, useful, and well-recognized by many build tools and frameworks.

## 10. Running Programs Consistently with JDK 25

This lesson uses finalized features; verifying the version **is more important than adding preview flags**.

### 10.1. Checking the JDK Compiler and Launcher

Linux/macOS:

~~~bash
java -version
javac -version
command -v java
command -v javac
~~~

Windows PowerShell:

~~~powershell
java -version
javac -version
Get-Command java
Get-Command javac
$env:JAVA_HOME
~~~

Use **JDK 25** `java` and `javac` for the examples in this lesson. If CI uses JDK 21 or 17, instance `main` code or compact source files are not a contract that can be used unchanged on those runtimes.

### 10.2. Compiling and Running an Explicit Class

~~~bash
javac --release 25 -d out GreetingApp.java
java -cp out GreetingApp Mai
~~~

If using a compact file:

~~~bash
java Welcome.java Lan
~~~

Or:

~~~bash
javac --release 25 -d out Welcome.java
java -cp out Welcome Lan
~~~

In the commands above:

- `--release 25` instructs the compiler to target Java 25 language features and APIs.
- `-d out` places class files in the output directory; the output directory must exist or be created by the build tool.
- `-cp out` looks for compiled classes in the `out` directory.
- `java Welcome.java` uses source-file launch mode, where the compiler performs compilation in memory and then launches.
- `--enable-preview` is not needed; nor is opening incubator modules or HotSpot experimental flags just to use JEP 512.

### 10.3. When Using Gradle, Maven, or an IDE

For applications with a standard structure:

- Configure the Java toolchain or JDK compiler to **25**.
- Ensure the runner/test JVM uses a compatible JDK (or uses the appropriate container image).
- If there are multiple `main` overloads, do not rely on the IDE only showing a green play icon to guess the selection; apply the JLS rules and run a check.
- For small programs, running the source file directly is very convenient. For Spring Boot or multi-module applications, keeping an explicit launcher class helps keep packaging and operations stable.
- To support older JDKs, do not treat instance `main` or compact source files as APIs that existed in Java 17; choose a lower release target and matching syntax in that case.

**Do not automatically add `--enable-preview`** to Maven/Gradle for this lesson: JEP 512 is final in Java 25. Only enable preview for other features that are actually still in preview status in the JDK being used.

## 11. CLI Application Example: From Simple to Parameterized

Scenario: write a currency conversion/pricing application illustrating **command-line args flow**, without calling an external API.

### 11.1. Version One: Compact Source File Without Parameters

~~~java
// QuickCalc.java
void main() {
    double price = 120_000;
    double taxRate = 0.08;
    IO.println("Tổng = " + (price * (1 + taxRate)));
}
~~~

~~~bash
java QuickCalc.java
~~~

The application can run immediately without an explicit class. This is a good way to prototype an idea or complete a small exercise.

### 11.2. Version Two: Instance main with String[] args

~~~java
// PriceWithTax.java
import java.util.Locale;

class PriceWithTax {

    private final double taxRate = 0.08;

    void main(String[] args) {
        if (args.length != 1) {
            IO.println("Sử dụng: java PriceWithTax <price>");
            return;
        }

        try {
            double price = Double.parseDouble(args[0]);
            if (!Double.isFinite(price) || price < 0) {
                throw new NumberFormatException("Giá trị không hợp lệ");
            }

            double total = price * (1.0 + taxRate);
            IO.println("Tổng = " + String.format(Locale.ROOT, "%.2f", total));
        } catch (NumberFormatException ex) {
            IO.println("Giá phải là số hữu hạn không âm.");
        }
    }
}
~~~

Run:

~~~bash
javac --release 25 PriceWithTax.java
java PriceWithTax 120000
~~~

Output:

~~~text
Tổng = 129600.00
~~~

This example intentionally avoids preview APIs, incubator modules, external libraries, or complex I/O. When reading command-line arguments is needed, the `main(String[])` form is the natural choice whether static or instance.

### 11.3. Migrating to a Large-Application Style Entry Point

If the application grows into multiple modules or needs DI/framework integration:

~~~java
// Application.java
public class Application {

    public static void main(String[] args) {
        // Bootstrap the system here.
        PriceService service = new PriceService();
        service.run(args);
    }
}
~~~

In this skeleton example, `PriceService` is a **self-implemented** business logic class. An architecture separating the entry point from business logic remains useful; the fact that Java 25 allows instance `main` does not mean every application must switch to an instance entry point.

## 12. Testing main Selection with a Small Matrix

You can organize the practice exercises into separate Java files; do not try to put all classes into a single public file.

| Test | Declaration | Invocation command | Expected observation |
| --- | --- | --- | --- |
| A | `public static void main(String[] args)` | `java A x y` | Receives two arguments |
| B | `static void main()` | `java B` | Runs without args |
| C | `void main()` | `java C` | JVM creates an instance |
| D | `void main(String[] args)` | `java D x` | Instance receives one argument |
| E | `protected static void main(String... args)` | `java E x y` | Varargs receives String array |
| F | `static main()` alongside `void main(String[])` | `java F x` | Selects instance with String[] |
| G | `static main(String[])` alongside `void main()` | `java G` | Selects static with String[] |
| H | `private static void main(String[])` only | `java H` | Launcher reports no candidate |
| I | `void main()` but missing no-arg constructor | `java I` | Instance launch fails |
| J | Compact file with only `void main()` | `java J.java` | Runs source file directly |

For each test, record:

1. Minimal reproducible source code.
2. `java -version` and `javac -version`.
3. Compilation result, execution status, and exact output.
4. Reason for method selection based on JLS 25.
5. Difference between compiler errors and launcher/runtime errors.

No preview flag needs to be enabled for any test here.

## 13. Limitations and Design Decisions to Understand

### 13.1. This Extends the Launch Protocol, Not Removes Classic main

`public static void main(String[] args)` is still supported. Modern Java releases continue to see many applications using a static entry point. JEP 512 makes small examples easier to read and allows a class containing instance logic to be launched more concisely.

### 13.2. Do Not Confuse 'Candidate' with 'Successful Execution'

A method with a valid signature does not guarantee the program will run:

- An instance method is selected, but an object cannot be created.
- The class is not on the classpath/module path.
- The Java launcher uses a JDK that does not support the compiled class file.
- A static initializer, constructor, or code inside `main` throws an exception.
- A runtime dependency is missing even though compilation succeeded.

Therefore, verify both **compile** and **run**. When using an instance `main`, include constructor cases in your application's test suite.

### 13.3. Do Not Confuse Explicit Classes and Compact Source Files

A compact source file does not declare an explicit class name and is unsuitable as an exported API across packages/modules. When an application has clear package boundaries, use explicit classes. However, **instance `main` in an explicit class** is completely valid and does not require using compact source.

### 13.4. Which Features in Java 25 Require Preview?

JEP 512 itself is **final**. Other capabilities in Java 25 may still be in preview, such as `StructuredTaskScope` or primitive patterns in `switch` (JEP 507); they have their own `--enable-preview` rules. Do not infer from the word "new" that every feature requires preview.

Other final features such as `ScopedValue`, module import declarations (JEP 511), flexible constructor bodies (JEP 513), and the Key Derivation Function API (JEP 510) have their own status. When a program simultaneously uses **another** preview feature, preview must be enabled because of that feature, not because of the finalized `main` forms.

### 13.5. Compatibility Limitations with Older JDKs

If an application needs to support older JDKs, choose the appropriate `--release` and avoid syntax that did not exist in that version. Java 25 is the minimum environment for JEP 512 in its final state. When upgrading to a newer JDK, check the corresponding Java Language Specification to confirm the launch protocol is unaffected by other changes; do not use guides from preview rounds prior to 25 to evaluate Java 25.

## 14. Self-Assessment Questions

1. In Java 25, are `public` and `static` mandatory on `main`? Why or why not?
2. Why are there 12 basic `main` forms? If `String[]` and `String...` are counted separately as syntactic styles, what is the number?
3. `private void main()` compiles, so why is it not a candidate entry point?
4. How does `main(String name)` differ from `main(String[] names)` in the launch protocol?
5. If a class has `static main()` and `void main(String[] args)`, which method is run?
6. Why can't `static main(String[])` and `void main(String[])` both be declared in the same class?
7. When the launcher selects an instance `main`, what condition must the constructor satisfy?
8. Does a compact source file have to declare a `class`? How does the compiler handle it?
9. Why should you write `IO.println(...)` instead of bare `println(...)` in Java 25 examples?
10. Can instance `main` only be used in compact source files, or also in explicit classes?
11. Does Java 25 require `--enable-preview` to use `void main()` and compact source files?
12. Why is `public static void main(String[] args)` still useful in Spring Boot applications or large CLIs?
13. Can `String... args` and `String[] args` overload each other?
14. Can an inherited `main` method be recognized by the launcher? What additional condition is needed for the instance case?
15. What information should be verified when local execution works but CI reports no suitable `main`?

## References

- [Java SE 25 JLS — §12.1.4 Invoke a main Method](https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html): defines candidates, selection order, instantiation, and inherited `main`.
- [Oracle Java 25 — Compact Source Files and Instance main Methods](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html): program examples, `IO`, running Java source files, and evolving into explicit classes.
- [OpenJDK JEP 512 — Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512): specification goals and final status in Java 25.
- [Oracle Java 25 — Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): confirms JEP 512 is final and changes to `java.lang.IO`.
- [Oracle JDK 25 — java Launcher](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): syntax for running classes, modules, and source files.
- [Oracle JDK 25 — javac Compiler](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): `--release` option and compiling Java 25 source code.
