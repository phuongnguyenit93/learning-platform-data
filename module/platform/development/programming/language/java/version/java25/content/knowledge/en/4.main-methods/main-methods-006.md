# Object Instantiation Conditions When the Launcher Invokes an Instance main

> **Chapter:** Main Methods  
> **Module:** `JAVA_VERSION_JAVA25` — explore Java 25 features still applicable in modern Java, including compact source files, module imports, flexible constructor bodies, and `ScopedValue`; the module also covers the KDF API, AOT cache, JFR, and JDK upgrade evaluation.  
> **Lesson focus:** How the Java 25 launcher creates an object when selecting a **non-`static` `main`**, class and constructor conditions, initialization order, failures before entering `main`, and how to verify accurately.

## 1. From Static main to Instance main in Java 25

Previously, the familiar entry point pattern for Java applications was `public static void main(String[] args)`. Starting in **Java 25**, JEP 512 (*Compact Source Files and Instance Main Methods*) became an official feature; you can write `void main()` or `void main(String[] args)` **without `static`**. This applies to both explicitly declared classes and compact source files. These syntaxes **are no longer preview** and do not require `--enable-preview` with JDK 25.

Ordinary class example (`Welcome.java`):

```java
class Welcome {
    private final String greeting = "Xin chào từ Java 25";

    void main() {
        System.out.println(greeting);
    }
}
```

Run:

```bash
java --version
java Welcome.java
```

Expected output:

```text
Xin chào từ Java 25
```

You do not see `new Welcome()` in the code, yet the launcher must have a `Welcome` object to invoke the **non-`static` `main()`** method and access `greeting`. If `static main` is used, this object-creation step is unnecessary.

**Core question:** what happens if the class has only parameterized constructors, the constructor throws an exception, the class is `abstract`, or both `static main(String[])` and instance `main()` exist? Answering those questions requires understanding **method selection first, object instantiation second**.

### Distinguishing Three Easily Confused Concepts

| Concept | When it occurs | Does it `new` an object? |
|---|---|---|
| **Class loading/linking** | Brings the class into the JVM, verifies and prepares metadata/bytecode | Not necessarily |
| **Class initialization** | Runs static field initializers, `static { ... }`, initializes superclasses per JVM rules | Not creating an instance of the target class |
| **Instance creation/initialization** | Allocates an instance, invokes the constructor and corresponding instance initializers | Yes |

With an instance `main`, both **class initialization** and **instance creation** can occur before the `main` body executes. With `static main`, the JVM still initializes the class before calling the `static` method, but does not have to create an instance of the launched class.

## 2. Which main Methods Does Java 25 Recognize?

According to **Java Language Specification (JLS) Java SE 25, §12.1.4**, a `main` method of the launched class is a candidate if:

- Its name is `main`, and its return type is **`void`**.
- It has **no parameters** or exactly **one parameter of type `String[]`** (`String...` is equivalent to `String[]`).
- Its access level is `public`, `protected`, or package-private (no access modifier written).
- It can be **`static`** or **instance**; declared in the launched class or inherited under Java member rules.

`private void main()` is **not** a launch candidate. `int main()`, `void main(int)`, or `void main(Object[])` are not valid candidates. `main` can declare `throws` like a normal Java method.

| Method declaration in Java 25 | Candidate main? | Needs instance creation if selected? |
|---|---|---|
| `public static void main(String[] args)` | Yes | No |
| `static void main()` | Yes | No |
| `void main()` | Yes | **Yes** |
| `protected void main(String... args)` | Yes | **Yes** |
| `public void main(String[] args)` | Yes | **Yes** |
| `private static void main(String[] args)` | **No** | Not applicable |
| `private void main()` | **No** | Not applicable |
| `static int main()` | **No** | Not applicable |
| `void main(Object[] args)` | **No** | Not applicable |

Having **multiple candidates** in a class does not by itself cause a compile error. Java 25 has specific selection rules—it does not pick randomly and does not automatically prioritize `static` over instance.

### Launcher Priority Rules

**First priority:** select `main(String[] args)` or `main(String... args)` if a candidate exists.

**Second priority:** if no `String[]` candidate exists, select parameterless `main()`.

Within each group, the candidate may be `static` or instance; that kind determines whether an object is created.

Example (`PickMain.java`):

```java
class PickMain {
    PickMain() {
        System.out.println("Đã gọi constructor");
    }

    // Instance, but not selected because a String[] candidate exists.
    void main() {
        System.out.println("Instance main()");
    }

    // Static with String[]: selected first.
    static void main(String[] args) {
        System.out.println("Static main(String[])");
    }
}
```

Running `java PickMain.java` prints:

```text
Static main(String[])
```

**The constructor does not run** because the selected method is `static`. This is an important example: merely seeing an instance `main()` in the source **is not enough** to conclude the launcher will create an object.

Conversely:

```java
class SelectInstance {
    static void main() {
        System.out.println("Static no-arg main");
    }

    void main(String[] args) {
        System.out.println("Instance main(String[]): " + args.length);
    }
}
```

Running `java SelectInstance.java a b` selects **instance** `main(String[])`, because **the `String[]` signature takes precedence over `main()`**, even though the latter is `static`.

## 3. Core Condition: Being Able to Instantiate the Launched Class

After selecting an **instance `main`**, the JLS describes instantiation **as evaluating an unqualified class instance creation expression with no arguments**, logically equivalent to:

```java
new TenLopKhoiChay();
```

Then `main` is invoked on the newly created instance. This expresses the **semantics**; it does not claim the launcher generates that exact line of Java source or uses a specific reflection API.

From this follow the practical conditions:

1. **The launched class must be instantiable.** An `abstract` class cannot be instantiated directly; an interface is not a class that can be `new`-ed in this way.
2. **There must be a usable no-argument construction path.** This can be a compiler-generated **default constructor** (when the class declares no constructors), or an explicitly declared no-argument constructor. Parameter-only constructors do not work because the launcher has no way to supply arbitrary dependencies/values.
3. **Initialization steps must complete normally.** If a static initializer, instance field initializer, superclass constructor, or target class constructor throws an error, `main` does not execute.
4. **Object creation must obey Java rules.** A non-`static` inner class requiring an enclosing instance, an unconstructible class, or invalid access/binary configuration can cause launch to fail.
5. **The selected method must actually be an instance method.** If a static `main(String[])` candidate takes priority, the launched class's constructor may not be needed.

**Portability recommendation:** for **explicitly declared classes**, provide a **non-`private`** no-argument constructor and a top-level or `static` nested instantiable class when designing an instance `main`. Avoid relying on `private` constructor handling specific to one JDK or launcher, as later JDK versions may behave differently. The goal is stable, readable, testable programs.

### Decision Table

| Characteristic of launched class | Launching instance `main` | Explanation |
|---|---|---|
| Normal class, no constructor declared | Usually **succeeds** | Java generates a no-arg default constructor if valid |
| Normal class with `public App()` | **Succeeds** if constructor completes | Launcher has a no-arg instantiation path |
| Normal class with `App(String name)` but no `App()` | **Fails when launching instance main** | No suitable constructor to invoke with 0 arguments |
| Normal class with `App()` that `throw`s | **Fails before entering main** | Constructor does not complete |
| `abstract` class with only instance `main` | **Fails if chosen as initial class** | Cannot directly instantiate an abstract class |
| `static main(String[])` selected | No instance creation needed | Can run even without a no-arg constructor |
| Compact source file with instance `void main()` | **Has a default constructor** | Compiler generates an implicitly declared class with a default no-arg constructor |
| `private void main()` is the only method | **No candidate main** | Does not pass the method selection step |

Some launcher errors may print different messages depending on vendor/patch version or source/class launch mode. **The Java 25 specification mandates launch failure when an instance cannot be created, but does not standardize exact launcher error message strings.**

## 4. Ordinary Class Without Declared Constructors: What Happens?

Create `SimpleEntry.java`:

```java
class SimpleEntry {
    String prefix = "Khởi tạo xong";

    void main() {
        System.out.println(prefix);
    }
}
```

No programmer-written constructor is present. The compiler generates a no-argument **default constructor** according to Java rules, so the launcher can create a `SimpleEntry` instance and then invoke `main`.

Try:

```bash
java SimpleEntry.java
```

Expected:

```text
Khởi tạo xong
```

If compiling separately:

```bash
javac --release 25 SimpleEntry.java
java SimpleEntry
javap -p SimpleEntry
```

The `javap` output typically includes a constructor like `SimpleEntry();`, generated by Java to create instances. `javap` helps inspect bytecode; it does not replace analyzing the JLS default rules. The constructor in an unnamed-package example does not need to be `public` when run with a compatible launcher.

### When the Superclass Lacks a No-Argument Constructor

**A subclass's default constructor is not guaranteed to compile.** If the superclass only has constructors requiring parameters, a subclass declaring no valid constructor can fail at compile time:

```java
class BaseService {
    BaseService(String serviceName) {}
}

class NeedsBase extends BaseService {
    // Declares no constructor; default constructor tries to call super()
    void main() {
        System.out.println("Không thể biên dịch như hiện tại");
    }
}
```

Here the error occurs at **compile time**, because there is no `BaseService()` for the default constructor to call. To use an instance `main`, you need a target-class constructor that calls `super(...)` with valid data while ensuring the **target class's no-argument constructor** is usable by the launcher:

```java
class BaseService {
    BaseService(String serviceName) {
        System.out.println("BaseService: " + serviceName);
    }
}

class ValidEntry extends BaseService {
    ValidEntry() {
        super("inventory");
    }

    void main() {
        System.out.println("Đã vào main");
    }
}
```

Compile and run the **target class** (since the example file contains both `BaseService` and `ValidEntry`):

```bash
javac --release 25 ValidEntry.java
java ValidEntry
```

Expected output:

```text
BaseService: inventory
Đã vào main
```

Use two separate files or independent code snippets; **do not** place two definitions of `BaseService` in the same practice source file.

## 5. Why Can't a Parameter-Only Constructor Be Used?

Example `RequiresConfiguration.java`:

```java
class RequiresConfiguration {
    private final String configuration;

    RequiresConfiguration(String configuration) {
        this.configuration = configuration;
    }

    void main() {
        System.out.println(configuration);
    }
}
```

This class **compiles** under Java 25 language rules:

```bash
javac --release 25 RequiresConfiguration.java
```

However, running:

```bash
java RequiresConfiguration
```

will fail when the launcher attempts to instantiate the class to call `void main()`: the class constructor requires a `String`, while the launch protocol passes no arguments to constructors. **Command-line arguments** (if any) are for `main(String[])`, not automatically used to invoke the launched class's constructor.

### Purpose-Built Fixes

If the configuration has a valid default, add a no-argument constructor and delegate:

```java
class RequiresConfiguration {
    private final String configuration;

    RequiresConfiguration() {
        this("default-profile");
    }

    RequiresConfiguration(String configuration) {
        this.configuration = configuration;
    }

    void main() {
        System.out.println(configuration);
    }
}
```

Running `java RequiresConfiguration` will print `default-profile`.

If the configuration **must come from the command line**, receive it in `main(String[])`, then instantiate **another business object** via a parameterized constructor:

```java
class CliEntry {
    void main(String[] args) {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                "Cần truyền tên môi trường: dev hoặc production");
        }

        ServiceRunner runner = new ServiceRunner(args[0]);
        runner.start();
    }
}

class ServiceRunner {
    private final String profile;

    ServiceRunner(String profile) {
        this.profile = profile;
    }

    void start() {
        System.out.println("Khởi chạy profile: " + profile);
    }
}
```

This snippet uses `CliEntry` with a **default constructor** so the launcher can create the entry point; `ServiceRunner` uses a one-argument constructor explicitly called by `main`. Compile and run as a class so you do not rely on the source-file launcher's first-class selection rule:

```bash
javac --release 25 CliEntry.java
java CliEntry production
```

Expected: `Khởi chạy profile: production`.

**Do not build a dependency injection framework inside the entry-point class's constructor** just to satisfy launcher requirements. For large applications, the entry point can stay slim while configuration, validation, and service construction live in appropriate business classes.

## 6. Initialization Order: static initializer → instance initializer → constructor → main

The launched class must be **initialized** before `main` invocation happens. When an instance is needed, Java also performs object initialization according to inheritance/constructor rules. With the following example, you can observe the order without special tools.

File `InitializationOrder.java`:

```java
class InitializationOrder {
    static {
        System.out.println("1. static initializer");
    }

    private final String text = initializeField();

    {
        System.out.println("3. instance initializer");
    }

    InitializationOrder() {
        System.out.println("4. constructor");
    }

    private String initializeField() {
        System.out.println("2. instance field initializer");
        return "ready";
    }

    void main() {
        System.out.println("5. instance main: " + text);
    }
}
```

Command:

```bash
java InitializationOrder.java
```

Expected output:

```text
1. static initializer
2. instance field initializer
3. instance initializer
4. constructor
5. instance main: ready
```

This is the order in an example whose **direct superclass is `Object`** and whose initializers are written in the sequence above. For a class with a custom superclass, `super(...)` and superclass initialization steps execute before subclass instance initialization completes; the exact order among fields/initializer blocks follows source order and JLS rules.

### Comparing the Static main Case

File `StaticEntry.java`:

```java
class StaticEntry {
    static {
        System.out.println("1. static initializer");
    }

    {
        System.out.println("KHÔNG chạy instance initializer");
    }

    StaticEntry() {
        System.out.println("KHÔNG gọi constructor");
    }

    static void main() {
        System.out.println("2. static main");
    }
}
```

Output of `java StaticEntry.java`:

```text
1. static initializer
2. static main
```

An easy check: `static main()` is accepted in Java 25 **without parameters**. Do not confuse "parameterless `main()`" with "instance `main()`": only when **the `static` keyword is absent** does the method require a receiver.

### Exceptions in Constructors and Initializers

```java
class BrokenConstructor {
    BrokenConstructor() {
        throw new IllegalStateException("Không kết nối được cấu hình");
    }

    void main() {
        System.out.println("Dòng này không được in");
    }
}
```

`javac --release 25 BrokenConstructor.java` can succeed; launching `java BrokenConstructor` fails because **the constructor throws an exception**, so Java never invokes the instance `main` body. Conversely, if a static initializer throws an error, the failure can occur **even before the instantiation step**.

Distinguishing when diagnosing:

| Failure stage | Typical symptom | What to check |
|---|---|---|
| Class loading/linking | Class not found or bytecode linkage error | Classpath/module-path, dependencies, classfile target |
| Class initialization | `ExceptionInInitializerError` or related type initialization error | Static field initializers, `static {}`, superclass |
| Instance creation | No no-arg constructor, cannot instantiate | Class declaration, constructors, and superclass |
| Instance initialization / constructor | Exception from initializer, `super(...)`, constructor | Stack trace from instantiation path |
| Method execution | Exception inside `main` itself | Logic inside `main` and called methods |

Error names and formatting printed by the launcher can vary across JDK builds; identifying the **failure stage** from the stack trace/throw site is more accurate than relying on an exact message string.

## 7. Compact Source File: Why Don't You Have to Write a Constructor?

A **compact source file** contains file-level members without a `class` declaration. Java 25 implicitly generates a top-level, `final` class in the **unnamed package**, extending `Object`, with a **default no-argument constructor** and containing the members written in the file.

File `Greeting.java`:

```java
String greeting = "Xin chào";

void main() {
    IO.println(greeting);
}
```

Run:

```bash
java Greeting.java
```

Output:

```text
Xin chào
```

Even without writing `class Greeting`, the field `greeting` and `void main()` are still **members of the implicitly declared class**. The launcher creates an object of that class using its default constructor and then invokes the instance `main`.

It can be compiled beforehand:

```bash
javac --release 25 Greeting.java
javap -p Greeting
java Greeting
```

In a typical JDK 25 build, `javap` shows a class corresponding to `Greeting.java`, a no-argument constructor, and `void main();`. **The class name in bytecode is determined by the host/compiler**; do not treat it as a public API that code in named packages tries to import or reference directly.

### Special Limitations of Implicitly Declared Classes

- **Cannot declare constructors.** A class from a compact source file has strictly the default constructor, with no custom constructors.
- **Cannot write `extends`/`implements` for the implicit class.** The implicit class is `final`, extends `Object`, and has no direct superinterfaces.
- **Cannot reference the implicit class by name from normal source code.** Use `this`, instance fields/methods, and nested classes when needed; do not assume the filename is a type name usable in source.
- **Must have a valid candidate `main`.** If it declares only helper methods and no launchable `main`, the compact compilation unit fails under Java 25 rules.
- **Cannot declare instance initializers, static initializers, or constructors directly at file level** as if it were an ordinary class body; move to an explicit class if these constructs are needed.
- **Can take a `String[]` parameter** if CLI arguments are needed:

```java
// File ArgsDemo.java
void main(String[] args) {
    IO.println("Số đối số: " + args.length);
}
```

Run:

```bash
java ArgsDemo.java alpha beta
```

Expected: `Số đối số: 2`.

`java.lang.IO` provides `IO.println(...)`; in Java 25 you **must write `IO.println`** or static-import the appropriate method yourself. Some Java 21–24 preview examples used unqualified `println(...)` via an older import mechanism that **is no longer the right way to teach final Java 25**. This is an example of removing outdated guidance.

### Choosing Compact vs. Ordinary Class?

Compact source files are useful for learning, small scripts, standalone CLI examples, and trying out APIs. If you need custom constructors, named packages, dependency injection, reusable APIs, class hierarchies, or production module structure, use **explicit classes**. Keeping application structure clear matters more than having fewer lines.

## 8. Inheriting main: Which Class Is the Created Object an Instance Of?

JLS Java 25 allows a launched class to have an **inherited candidate `main`**. That does **not** mean the launcher creates an instance of the class declaring the method; if the selected `main` is an instance method, the launcher creates an instance of **the launched class**.

Example `InheritedEntry.java`:

```java
class BaseEntry {
    BaseEntry() {
        System.out.println("BaseEntry constructor");
    }

    void main() {
        System.out.println("main được kế thừa");
        System.out.println("Runtime class: " + getClass().getSimpleName());
    }
}

class InheritedEntry extends BaseEntry {
    // Does not declare main: inherits BaseEntry.main().
}
```

Compile and run the explicit class name:

```bash
javac --release 25 InheritedEntry.java
java InheritedEntry
```

Expected:

```text
BaseEntry constructor
main được kế thừa
Runtime class: InheritedEntry
```

The launcher creates **`InheritedEntry`** (with `new InheritedEntry()` semantics); executing the superclass constructor is part of constructing the subclass object. Therefore, if the subclass has only parameterized constructors, or is `abstract`, launching an instance `main` can still fail **even though the method resides in the superclass and the superclass has a no-arg constructor**.

### Instance main Inherited from an Interface Default Method

An interface can declare `default void main()` as a candidate `main` that an implementing class inherits:

```java
interface GreeterEntry {
    default void main() {
        System.out.println("Hello from default main");
    }
}

class DefaultMainApp implements GreeterEntry {
}
```

Launch using the class:

```bash
javac --release 25 DefaultMainApp.java
java DefaultMainApp
```

Expected: `Hello from default main`.

This is a capability of Java 25, though you are **not required** to choose this design in every product. It can hurt readability if the application's starting point is "hidden" across multiple inheritance layers; for large projects, an explicit entry point is generally easier to maintain.

## 9. Cases Where You Should Not Rely on the Launcher for Instantiation

Some classes have characteristics that make `new InitialClass()` unsuitable:

| Case | Why not use as default instance entry point? | Suitable approach |
|---|---|---|
| `abstract class` with `void main()` | Cannot directly instantiate an abstract class | Use a concrete class with a valid no-arg constructor |
| Non-static inner class | Needs an enclosing instance (`outer.new Inner()`), incompatible with unqualified no-arg creation | Put the entry point in a top-level or `static` nested class |
| Constructor requiring parameters | Launcher does not auto-resolve dependencies | Use a no-arg entry point and construct services with proper data inside `main` |
| Constructor with failing side effects | Initialization breaks before `main` even runs | Minimize constructor side effects; move I/O/startup into an appropriate service |
| Only `private main()` | Not a candidate `main` | Use package-private/protected/public per Java 25 rules |
| Class with higher-priority static `main(String[])` | Does not enter the remaining instance `main` | Check which candidate is selected; use another name for helpers |
| Record/enum with special construction model | Not designed for the launcher to supply arbitrary constructor values | Use a separate entry-point class to construct record/enum values and run business logic |
| Large Spring/DI application | Lifecycle and dependency graph are controlled by the framework | Keep the entry point small; let the framework create beans and manage lifecycle |

**Do not blindly fix a class by adding an empty constructor and leaving objects in an invalid/incomplete state.** If a class needs a `repository`, `credentials`, or mandatory config, an "empty" no-arg constructor may just push failures from startup into runtime. Separate the launcher class from business objects requiring dependency injection.

### Caution with Private Constructors

Java 25/JEP 512 specifies creating an instance with the semantics of a no-argument class instance creation expression. For **classes with a private constructor**, exact behavior across launchers/JDK patches and later Java versions can differ; empirical differences have been observed between JDK 25 and JDK 27. To keep documentation and source code durable long-term, **do not rely on the launcher's ability to invoke a `private` constructor**. Use an ordinary class with an appropriately accessible no-argument constructor, or `static main` when no instance is needed.

Changing a `private` constructor to `public` just to "make it launchable" can break singleton/factory design invariants; consider using a separate entry point instead.

## 10. Verifying with `java`, `javac`, and `javap` on JDK 25

This exercise focuses on **final** Java 25, so you only need a full JDK 25 installation. First confirm the tools actually use the same version:

```bash
java --version
javac --version
javap --version
```

The output must show Java 25 and `javac` 25. When multiple JDKs are present, the IDE and CLI may use different builds; the results below are reliable only if the source launcher, compiler, and JVM running the class are all JDK 25.

### 10.1. Trying Both Independent Ways to Run

With `SimpleEntry.java` as an ordinary class having an instance `main`:

```bash
# Way A: source-file launch (compiled during launch)
java SimpleEntry.java

# Way B: compile first, launch class
javac --release 25 SimpleEntry.java
java SimpleEntry

# Inspect the compiler-generated constructor
javap -p SimpleEntry
```

With the compact source file `Greeting.java`, both ways also work:

```bash
java Greeting.java
javac --release 25 Greeting.java
java Greeting
javap -p Greeting
```

In projects with multiple classes/packages, prefer `javac`/Maven/Gradle and then run the **fully qualified class name** chosen as the entry point. The source-file launcher has its own initial-class selection rules; do not confuse the source filename with the ability to automatically invoke an arbitrary different class inside the file.

### 10.2. Test Confirming Constructor Runs Only When Instance main Is Selected

File `ConstructorProbe.java`:

```java
class ConstructorProbe {
    static int instances;

    ConstructorProbe() {
        instances++;
        System.out.println("constructing instance " + instances);
    }

    void main(String[] args) {
        System.out.println("instance main, args=" + args.length);
    }

    static void main() {
        System.out.println("static no-arg main");
    }
}
```

The command `java ConstructorProbe.java first second` expects:

```text
constructing instance 1
instance main, args=2
```

Even with a parameterless `static main()`, Java 25 selects instance `main(String[])` and therefore instantiates the object. You can change `void main(String[] args)` to `void main(int number)` (no longer a candidate) to observe the program switch to **`static main()`** and skip calling the constructor.

Another example (`StaticPreferred.java`):

```java
class StaticPreferred {
    StaticPreferred(String required) {
        throw new AssertionError("Không được tạo đối tượng");
    }

    static void main(String[] args) {
        System.out.println("static main selected");
    }

    void main() {
        System.out.println("instance main not selected");
    }
}
```

Running `java StaticPreferred.java` still succeeds, even **without a no-argument constructor**: the launcher selects static `main(String[])`, so it does not create an instance. That is why you must check **which method is selected first** before concluding that a missing constructor will break the program.

### 10.3. Which Commands Do Not Need `--enable-preview`?

```bash
javac --release 25 SimpleEntry.java
java SimpleEntry

javac --release 25 Greeting.java
java Greeting
```

Both compact source files and instance `main` are **final** in Java 25. You do not need to add `--enable-preview` to enable JEP 512. If an IDE demands preview to understand `void main()` in Java 25, check the parser/compiler settings and IDE version; do not enable preview by default merely to work around an older editor.

## 11. Diagnosing Failures: Where Does the Error Originate?

A class can fail to run because **`main` is invalid**, **`main` is valid but instantiation fails**, or **instantiation succeeds but `main`'s logic fails**. Do not lump them all together as "Java couldn't find `main`."

| Symptom | Cause to check | How to handle |
|---|---|---|
| Launcher reports no valid `main` found | Only `private main`, wrong return type, wrong parameters | Use `void main()` or `void main(String[])` with valid access |
| Compiles cleanly, yet launcher reports no no-arg constructor | Has instance `main` and class only has arg-taking constructors | Add a valid no-arg entry point or use static `main` |
| `ExceptionInInitializerError` | Static initializer or part of class initialization failed | Inspect the root cause of static initialization |
| Exception before the first line in `main` | Instance initializer, superclass constructor, or constructor threw | Set a log/breakpoint in the constructor; inspect stack trace |
| `abstract` class chosen as instance `main` entry point | Cannot instantiate the initial class | Choose a concrete class with a suitable constructor |
| Non-`static` inner class used as entry point | No enclosing instance matching how the launcher creates objects | Use a top-level or nested `static` class |
| `void main()` exists, yet constructor never runs | Launcher chose another static `main(String[])` | Compare candidates against JLS selection order |
| Both `static main()` and `void main(String[])` exist | Launcher chooses the parameterized instance method | Check the constructor; do not rely on static priority |
| `UnsupportedClassVersionError` | Running JVM is older than target bytecode | Check `java --version`, bytecode, runtime image |
| Works in IDE, fails in Gradle/Maven | Different JVM/toolchain, plugins, or IDE launcher | Specify JDK, toolchain, and release explicitly |
| Need to pass config into entry-point constructor | Launcher does not pass CLI args into constructor | Read args in `main` and construct a separate service |

### Steps to Distinguish the Three Stages

1. **Compile:** run `javac --release 25 File.java`. If constructor/default-superclass errors occur here, fix declarations/constructor chains first.
2. **Launch:** run `java TenLop` after compiling. If an **instantiation failure** occurs, check the actually selected `main` signature and no-arg constructor.
3. **Execute:** once the first line of `main` prints, remaining errors belong to `main` logic or code it calls. Use a debugger, stack trace, and targeted tests.

There is no need to open reflection access with `--add-opens` or use `Unsafe.allocateInstance()` to "bypass" entry-point conditions. Those are not part of Java 25's normal launch protocol, can break constructor invariants, and hurt maintainability.

### Relation to Flexible Constructor Bodies

Java 25 also finalized **Flexible Constructor Bodies** (JEP 513). This feature allows certain validation statements before calling `super(...)` or `this(...)` under language constraints, but it **does not** change the launcher rules for instance `main`: the launched class must still be instantiable via a no-argument constructor path.

Example:

```java
class CheckedEntry {
    CheckedEntry() {
        String value = System.getProperty("app.mode", "demo");
        if (value.isBlank()) {
            throw new IllegalArgumentException("app.mode không hợp lệ");
        }
        super();
        System.out.println("constructor: " + value);
    }

    void main() {
        System.out.println("instance main");
    }
}
```

In Java 25, the validation block before `super()` can be valid under JEP 513 because it does not access `this`/instance in the early construction phase. If the condition throws, `main` is not invoked. **Flexible constructor bodies** only make constructor code more flexible; they do not let the launcher pass dependencies into a one-argument constructor.

## 12. Designing Program Entry Points for Real Applications

Instance `main` makes small programs easier to read, but it does not necessarily replace every production entry point. The decision should be based on lifecycle and configuration mechanisms:

| Case | Design to consider | Reason |
|---|---|---|
| First Java lessons, single-file CLI examples | Compact `void main()` | Default constructor, concise code, final in Java 25 |
| Small CLI tool with instance state | Explicit class + no-arg instance `main` | Has instance fields/helpers and clear construction |
| Application needing CLI args | `void main(String[])` or `static void main(String[])` | Read data in `main`, validate, then pass to a service |
| Large framework apps (Spring Boot, Jakarta, Quarkus...) | Entry point per framework/version docs | Framework manages beans, DI, lifecycle, and startup failures |
| Library needing a public API | Explicitly declared classes, not relying on compact classes | Clear API/package/module boundaries |
| Immutable class needing parameterized constructor | Do not force a no-arg constructor just for instance `main` | Preserve invariants; use a separate entry point |
| Startup flow with I/O resources and complex config | Lightweight entry point and separately managed service | Easy to test, clear error reporting, avoids heavy side effects in constructors |

Example entry point combining instance `main` with a service that has dependencies:

```java
class ApplicationEntry {
    void main(String[] args) {
        String mode = args.length == 0 ? "demo" : args[0];
        ApplicationService service = new ApplicationService(mode);
        service.start();
    }
}

final class ApplicationService {
    private final String mode;

    ApplicationService(String mode) {
        if (mode.isBlank()) {
            throw new IllegalArgumentException("mode rỗng");
        }
        this.mode = mode;
    }

    void start() {
        System.out.println("Start mode: " + mode);
    }
}
```

`ApplicationEntry` has a default no-arg constructor; `ApplicationService` is still guaranteed to be configured before use. This is a better approach than adding an empty constructor to `ApplicationService` and having to accept `mode == null`.

### Impact on JDK Upgrades and Build Tools

- When **compiling with Java 25** for sources using instance `main`/compact source, set the matching language level/release (`--release 25`) and select a JDK 25 compiler.
- When **the product must still run on Java 21**, keep source/APIs compatible with that target; do not introduce Java 25 syntax into artifacts targeting older releases.
- Maven/Gradle/IDEs supporting Java 25 must be configured consistently. A source file running via `java File.java` does not prove that all packaging/analysis/test tasks of the project run properly.
- Test class launch, source-file launch if used by the project, and some programs using inheritance or custom constructors to catch build/launcher errors.
- Do not assume a build tool will automatically pick the entry point when packaging multiple classes with `main`; declare the **main class** or launcher/task explicitly according to the plugin/framework used.

## 13. Practice Exercises: Predicting Correctly When an Instance Is Created

### Exercise 1 — Two main Candidates

```java
class QuizOne {
    QuizOne() {
        System.out.println("constructor");
    }

    void main() {
        System.out.println("instance main");
    }

    static void main(String[] args) {
        System.out.println("static main");
    }
}
```

Question: what does `java QuizOne.java` print, does the constructor run, and why?

**Hint:** consider the **`String[]` signature** priority before static/instance.

### Exercise 2 — Parameterized Constructor Only

```java
class QuizTwo {
    QuizTwo(int port) {}

    void main(String[] args) {
        System.out.println("Server ready");
    }
}
```

Question: can `javac --release 25 QuizTwo.java` succeed? What about `java QuizTwo`? Can `java QuizTwo 8080` make the launcher automatically invoke `QuizTwo(8080)`?

### Exercise 3 — Initialization Failure

```java
class QuizThree {
    static {
        System.out.println("static ready");
    }

    QuizThree() {
        throw new IllegalStateException("constructor failed");
    }

    void main() {
        System.out.println("main ready");
    }
}
```

Question: which line can print before the program errors out? Does the failure happen before or after `main` selection?

### Exercise 4 — Compact Source File

```java
// File: QuizFour.java
String name = "Java 25";

void main() {
    IO.println(name);
}
```

Question: who creates the constructor? Can `QuizFour(String name)` be added directly at file level? Why is `this` usable even though no class was declared?

### Exercise 5 — Inheritance

```java
class ParentEntry {
    void main() {
        System.out.println(getClass().getSimpleName());
    }
}

class ChildEntry extends ParentEntry {
    ChildEntry(String name) {}
}
```

Question: after successful compilation, does running `java ChildEntry` enter `ParentEntry.main()`? If a valid `ChildEntry()` is added, what is the expected output?

### Summary Answers

1. **QuizOne:** prints `static main`, does not print `constructor`; `main(String[])` takes priority and is static.
2. **QuizTwo:** compiles cleanly, but launching the instance `main` cannot create an object because there is no no-arg constructor. CLI arguments are not automatically mapped to constructors.
3. **QuizThree:** may print `static ready`, then fails when calling the constructor; does not print `main ready`.
4. **QuizFour:** the compiler provides the default constructor of the implicitly declared class. A compact source file cannot declare custom constructors; instance `main` and fields reside in the implicit class, so `this` is meaningful.
5. **ChildEntry:** `main` is inherited, but the launcher cannot instantiate `ChildEntry` with only a parameterized constructor; adding a valid no-arg constructor makes the program print `ChildEntry`.

## 14. Automated Verification and Completion Criteria

In a practice directory using **JDK 25**, create the small files from this lesson and record compile/launch results. The goal of testing is not to assert launcher error strings character-by-character, but to verify **success or failure at the right stage**.

| Test case | Compile | Launch | Evidence |
|---|---|---|---|
| Class with no constructor declared, `void main()` | Pass | Pass | Prints message in `main` |
| Class with no-arg constructor, instance `main(String[])` | Pass | Pass | Constructor before `main`, args passed properly |
| Class with only parameterized constructor, instance `main` | Pass | **Fail** | No no-arg instantiation path found |
| Class with throwing constructor, instance `main` | Pass | **Fail** | Constructor throws before printing first line of `main` |
| Class with static `main(String[])` and instance `main()` | Pass | Pass | No instance created, selects static `main` |
| Class with static `main()` and instance `main(String[])` | Pass | Pass | Creates instance, selects parameterized instance `main` |
| Compact source `void main()` | Pass | Pass | Default no-arg constructor of implicit class |
| Class inheriting instance `main`, valid no-arg constructor | Pass | Pass | `getClass()` gives the launched class's name |
| Abstract class as initial class with instance `main` | May pass | **Fail** | Cannot instantiate abstract initial class |
| Subclass default constructor when superclass lacks no-arg | **Fail** | Does not run | Constructor chain error at compile time |
| Only `private void main()` | Source may pass | **Fail** | No valid candidate `main` |

You can build a smoke test via a CI script running `javac --release 25` and `java -cp ...` in a JDK 25 environment. For **expected-failure cases**, assert a non-zero exit code and stage-relevant information rather than treating any error as a pass. Do not use JDK 21 with `--enable-preview` to simulate Java 25; JEP 512 semantics in earlier preview builds are not identical to final Java 25.

### End-of-Lesson Checklist

- Accurately explain how Java 25 identifies a **candidate `main`** and prioritizes `main(String[])` over `main()`.
- Identify when the launcher must create an instance and when static `main` does not need one.
- Distinguish the implicit default constructor of an ordinary class from the **mandatory default constructor** in a compact source file.
- Explain why a parameter-only constructor prevents instance `main` from launching even though source code compiles.
- Know the order of class initialization, instance initialization, constructor, and `main` body; understand at which step failures occur.
- Predict behavior for inherited `main`, abstract classes, inner classes, and classes with multiple `main` candidates.
- Use `java`, `javac --release 25`, and `javap` to verify; do not rely on preview/legacy examples.

## 15. References and Rules for Using Current Knowledge

1. [JLS Java SE 25 — §12.1.4 Invoke a `main` Method](https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html#jls-12.1.4): candidate list, `String[]`/no-arg selection order, and instantiation semantics for the initial class.
2. [JLS Java SE 25 — §12.5 Creation of New Class Instances](https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html#jls-12.5): how objects are created and initialized.
3. [JLS Java SE 25 — §8.8.9 Default Constructor](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.8.9): default constructors and inheritance rules.
4. [JLS Java SE 25 — §8.1.8 Implicitly Declared Classes](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.1.8): classes of compact compilation units, `final` nature, and default constructor.
5. [Oracle Java 25 — Compact Source Files and Instance main Methods](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html): syntax, implicit classes, launch protocol, and `java.lang.IO`.
6. [JEP 512 — Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512): feature finalized in Java 25.
7. [Oracle Java 25 — Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): distinguishing final Java 25 from older previews.
8. [JEP 513 — Flexible Constructor Bodies](https://openjdk.org/jeps/513): changes allowing statements before `super()`/`this()`; does not change the instance `main` selection contract.
9. [Oracle JDK 25 — `java` launcher](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html) and [`javac`](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): running source/class files and compiling.

**Currency principle:** This lesson describes **officially released Java 25**; Java 21–24 preview examples regarding unnamed classes, implicit static imports, or the launcher may differ. When moving to a newer JDK, consult that version's JLS before relying on constructor details or error messages; for fundamentals, prefer clear no-arg constructors and easily testable entry points.
