# Instance `main` With or Without `String[]` Parameter: Writing Compact Java Programs Properly

> **Chapter:** Compact Source Programs  
> **Module:** `JAVA_VERSION_JAVA23` — examines improvements introduced around Java 23 that remain valuable for modern Java, especially Javadoc Markdown, tooling, libraries, and language evolution trends; always distinguishes standardized mechanisms from preview/incubator features.  
> **Reference Status:** 29/11/2026. **Java 23/JEP 477** provided *Implicitly Declared Classes and Instance Main Methods* in **Third Preview**. Starting in **Java 25/JEP 512**, the feature was **standardized** under the name *Compact Source Files and Instance Main Methods* and continues in **JDK 27**. The applied examples in this lesson target **JDK 25+**, **without** `--enable-preview`. Syntax/IO from JDK 23 are mentioned solely to avoid confusion during upgrades, not as the recommended approach for new deployments.

## 1. Why Does Java No Longer Start With `public static void main(String[] args)`?

The familiar pattern has existed for a long time:

```java
public class HelloTraditional {
    public static void main(String[] args) {
        System.out.println("Xin chào Java!");
    }
}
```

This pattern is **still valid and still supported** on current JDKs. However, it forces beginners to immediately learn many concepts unnecessary for a small example: `public`, `class`, `static`, the `String[]` array type, and method parameter syntax.

Starting in **JDK 25**, a *compact source file* can consist solely of:

```java
void main() {
    IO.println("Xin chào Java!");
}
```

Save this content as `HelloCompact.java` and run with JDK 25, 26, or 27:

```bash
java HelloCompact.java
```

**Expected** output:

```text
Xin chào Java!
```

When needing to retrieve arguments passed on the command line, simply declare the other variant:

```java
void main(String[] args) {
    IO.println("Số đối số: " + args.length);
}
```

**Both patterns are valid instance `main` methods**, as neither has the `static` modifier. The core distinction in this lesson is **with or without the `String[]` parameter**, which affects how the program receives arguments and the Java launcher's entry-point selection rules.

### 1.1. Learning Outcomes

After this lesson, the reader should be able to:

1. Write **`void main()`**, **`void main(String[] args)`**, and the `String... args` variant on **JDK 25+**.
2. Understand how an **instance method** differs from a **static method** in that the launcher must instantiate an object when calling instance `main`.
3. Know that **CLI arguments** are passed into `String[]` and when running `main()` they are **not passed** into the method.
4. Correctly explain the **priority rule**: `main(String[])` is chosen before `main()`, **without giving `static` separate precedence**.
5. Distinguish a *compact source file* (no explicit class declaration) from an *ordinary/named class*, which can also contain an instance `main`.
6. State the remaining requirements: `void` return type, valid parameters, **non-`private`** access, and a no-argument constructor when a named class needs instantiation.
7. Correctly use `java File.java`, `javac --release 25 File.java`, and `java ClassName`; know the difference between **JVM options** and **program arguments**.
8. Migrate JDK 23 preview examples to current stable APIs/syntax, no longer relying on preview flags or legacy IO imports.

## 2. Timeline: Java 23 Was Preview, Java 25 Is the Standard Milestone

| JDK | JEP | Status at Release | Meaning for This Lesson |
|---|---|---|---|
| **21** | [JEP 445](https://openjdk.org/jeps/445) | First Preview | Began exploring unnamed classes and instance `main`. |
| **22** | [JEP 463](https://openjdk.org/jeps/463) | Second Preview | Continued prototyping launch protocol and compact source programs. |
| **23** | [JEP 477](https://openjdk.org/jeps/477) | **Third Preview** | Historical milestone of the Java 23 module; still required preview flags at that time. |
| **24** | [JEP 495](https://openjdk.org/jeps/495) | Fourth Preview | Still not an official Java SE language feature. |
| **25** | [JEP 512](https://openjdk.org/jeps/512) | **Final / Permanent** | *Compact Source Files and Instance Main Methods* became a standard mechanism. |
| **26–27** | Continues finalized feature | **Standard** | Examples in this lesson can run without `--enable-preview`. |

**Why not use the JDK 23 guide verbatim?**

- The 2024 mechanism was classified as **preview**, subject to change across rounds and runnable only with the matching **preview compiler/runtime version**.
- Starting in JDK 25, the official name is **compact source files**, and certain I/O details changed. In the JDK 23 preview, static methods of `java.io.IO` were auto-imported in compact programs. In the final version, **`java.lang.IO`** is the standard class and requires calling **`IO.println(...)`** (or explicit static import), rather than unqualified `println(...)` by default.
- `--enable-preview` is unnecessary when using only this feature on JDK 25–27. Adding the flag “just to be safe” is unnecessary and complicates build policy evaluation.
- A class file depending on Java 23 preview **does not become portable** merely by running on a newer JVM; **port the source and recompile** for the target JDK.

### 2.1. Choosing Development Tools

```bash
java --version
javac --version
```

**Requirement for the examples below:** JDK **25 or later**, ideally a vendor/build supported throughout the product lifecycle. **JDK 25 is LTS**, so it usually fits projects needing longer maintenance cycles; JDK 27 is a recent feature release at the time of writing. Always check the vendor's support policy, rather than assuming every feature release has the same security update duration.

## 3. What Is a Compact Source File Really?

A **compact source file** contains declarations outside an explicit `class` declaration. The compiler treats them as members of an **implicitly declared class**. This **does not mean Java has become a different scripting language**: methods still live inside a class under Java's model and still compile into bytecode/JVM classes.

Per the [Oracle JDK 27 Language Guide](https://docs.oracle.com/en/java/javase/27/language/compact-source-files-instance-main-methods.html), an implicitly declared class:

- Is a **top-level final class** in the **unnamed package** belonging to the **unnamed module**.
- Extends `java.lang.Object`; cannot explicitly declare `extends` or `implements`.
- Has a **default no-argument constructor**; other constructors cannot be defined.
- Contains the fields, methods, and nested member types appearing in the compact source file.
- **Must have a launchable `main`**; omitting it is rejected by the compiler.
- **Cannot be referenced by its name** from Java source; you cannot `new ImplicitClass()` to use it as a public API.
- Can use `this` in instance methods and access instance fields/methods normally.

Example `Greeting.java`:

```java
String greeting = "Xin chào";       // instance field

String format(String name) {         // instance method
    return greeting + ", " + name + "!";
}

void main() {                       // instance main
    IO.println(format("Minh"));
}
```

Run:

```bash
java Greeting.java
```

Output:

```text
Xin chào, Minh!
```

**Key point:** `greeting` and `format` do not need `static` because they are declared in compact source. `main` is an instance method, so it can directly invoke `format(...)` or `this.format(...)`. The JVM/launcher is responsible for instantiating the implicit instance.

### 3.1. Comparison Table: Compact vs. Ordinary Class

| Criterion | Compact Source File | Ordinary / Named Class |
|---|---|---|
| Explicit `class` declaration | **Not needed**. | **Required**. |
| Class name in source | Compiler-chosen name cannot be referenced. | Explicit identifier name, usable for imports/creation/APIs. |
| `void main()` | **Valid, final starting in JDK 25**. | **Also valid** on JDK 25+. |
| `void main(String[] args)` | Valid and reads CLI arguments. | Valid and reads CLI arguments. |
| Constructor | Default no-args; cannot declare new ones. | Can define constructors; instance main needs object instantiation. |
| Fields / helper methods | Members of the implicit class. | Members of the named class. |
| Package / module | Implicit class in unnamed package/module. | Can reside in an appropriate named package/module. |
| When to use | Introductory learning, short CLIs, demos, small Java scripts. | Libraries/public APIs, frameworks, multi-package/module services. |

**Important:** **Instance main is not restricted to compact source files**. A named class with `void main()` is a valid program from Java 25+.

## 4. Case A — Parameterless `void main()`

File `HelloNoArgs.java`:

```java
void main() {
    IO.println("Hello từ instance main()!");
}
```

Command:

```bash
java HelloNoArgs.java
```

Output:

```text
Hello từ instance main()!
```

No `public`, `static`, or `String[] args`. On JDK 25+, this method is **launchable** because its name is `main`, it returns `void`, has no parameters, and has package-private access (since no modifier is written). The launcher instantiates the implicit class and calls the method.

### 4.1. What If the User Passes Arguments Anyway?

```bash
java HelloNoArgs.java alpha "beta gamma"
```

The program still prints only:

```text
Hello từ instance main()!
```

**Reason:** the `java` launcher still collects the tokens after the source-file as **program arguments**, but the selected method `main()` **has no parameter to receive that array**. No `args` variable is created inside the method scope. The arguments **do not become global variables**, are not automatically fed into I/O, and do not cause an error simply because count > 0.

That **does not** turn `void main()` into a CLI tool capable of reading arguments without other code: if command-line parsing is required, write **`void main(String[] args)`**.

### 4.2. Instance State When Calling `main()`

File `CounterNoArgs.java`:

```java
int counter = 0;

void increment() {
    counter++;
}

void main() {
    increment();
    increment();
    IO.println("counter=" + counter);
}
```

Run:

```bash
java CounterNoArgs.java
```

Output:

```text
counter=2
```

This is **instance state** of an object created by the launcher. There is no need to change every field/helper method to `static` just to call it from `main`. However, **do not confuse a startup-created instance with an application-scoped singleton**: each new JVM launch has a separate lifecycle; multiple runs do not preserve state across processes.

### 4.3. When Should `main()` Be Chosen?

Choose it when the program **does not need** external arguments, such as a data-printing lesson, testing an API, or a CLI running a fixed task. This is an **intentional omission of parameters**, not a “less official” version of `main(String[])`.

When configuration is needed, config/environment can be read like a normal application, but **do not hide argument requirements in undocumented environment variables**. If the CLI must support `--help`, `--input`, filenames, or batch sizes, explicit `main(String[])` is much better.

## 5. Case B — `void main(String[] args)` Receiving Arguments

File `HelloArgs.java`:

```java
void main(String[] args) {
    IO.println("Số đối số = " + args.length);
    for (int i = 0; i < args.length; i++) {
        IO.println("args[" + i + "] = " + args[i]);
    }
}
```

Run:

```bash
java HelloArgs.java alpha "beta gamma" 42
```

Output:

```text
Số đối số = 3
args[0] = alpha
args[1] = beta gamma
args[2] = 42
```

**Why is `"beta gamma"` one element?** The shell groups characters inside quotes into **one argument**; the launcher receives the list from the OS and puts it into `String[]`, without re-splitting on spaces. On PowerShell, parts with spaces should likewise be quoted:

```powershell
java HelloArgs.java alpha "beta gamma" 42
```

**CLI data is always strings**. The value `42` arrives in Java as `String "42"`, not automatically converted to `int`; if arithmetic is wanted, parse and validate it.

### 5.1. Empty `args` Array When Nothing Is Passed

```bash
java HelloArgs.java
```

Output:

```text
Số đối số = 0
```

**Do not write `args[0]` without first checking `args.length`.** When the array is empty, accessing index 0 throws `ArrayIndexOutOfBoundsException`. Checking `args == null` is unnecessary in the standard launcher flow, as the launcher passes a **valid array** for the `String[]` signature; however, a helper method called directly by other code might receive `null`, in which case set an explicit contract.

### 5.2. Validated CLI: Adding Two Numbers Example

File `AddNumbers.java`:

```java
void main(String[] args) {
    if (args.length != 2) {
        System.err.println("Usage: java AddNumbers.java <a> <b>");
        System.exit(2);
    }

    try {
        long a = Long.parseLong(args[0]);
        long b = Long.parseLong(args[1]);
        long total = Math.addExact(a, b);
        IO.println("Tổng = " + total);
    } catch (NumberFormatException ex) {
        System.err.println("a và b phải là số nguyên hợp lệ.");
        System.exit(2);
    } catch (ArithmeticException ex) {
        System.err.println("Tổng vượt giới hạn long.");
        System.exit(2);
    }
}
```

Run:

```bash
java AddNumbers.java 12 -4
# Tổng = 8

java AddNumbers.java 12
# Prints Usage message and returns exit code 2.

java AddNumbers.java ten 5
# Prints integer error and returns exit code 2.
```

**Correctness:** `Long.parseLong` parses from string, rejecting `ten`; `Math.addExact` detects overflow instead of silently wrapping around. For a real CLI, consider returning consistent exit codes, writing to stderr, providing `--help`, bounding input size, and avoiding logging sensitive data from args.

**Limitation of `System.exit`:** it terminates the **entire JVM**, so it should not be used in a method called like a library or in a unit test needing to keep the process alive. In a standalone small app it is usable; in large products, separate business logic into testable helpers and keep exit-code decisions in the launcher layer.

## 6. Equivalent Parameter Form: `String... args`

Java allows declaring **varargs** instead of an array parameter:

File `VarargsMain.java`:

```java
void main(String... args) {
    IO.println("Các tham số: " + java.util.Arrays.toString(args));
}
```

Command:

```bash
java VarargsMain.java red blue green
```

Output:

```text
Các tham số: [red, blue, green]
```

In the **launcher** context, `void main(String... args)` has the exact same argument-receiving model as `void main(String[] args)`; at the Java method declaration level, varargs is represented as a **`String[]` array** parameter.

**Cannot declare both signatures in the same class:**

```java
// INVALID example, only to recognize the "method main(String[]) is already defined" error.
void main(String[] args) { }
void main(String... args) { }
```

The two methods have the **same signature** once varargs is desugared to an array, so the compiler rejects the **duplicate declaration**. They are **not** two overloads with different precedence.

### 6.1. Parameter Variable Name Does Not Matter

`void main(String[] items)`, `void main(String[] args)`, and `void main(String... values)` are all valid. `args` is a **programmer-chosen parameter name**, not a keyword. The type must be an **array of `java.lang.String`** (or equivalent varargs), not a single `String`.

## 7. `main` Selection Rule: Prioritize Parameter, Not `static`

This is the **most important rule when multiple `main`s exist**. Per **Java Language Specification 27 §12.1.4**, the launcher looks for a *candidate main method* returning `void`, with `public`, `protected`, or package-private access, and having one of two forms:

- **One parameter** of type `String[]` or `String...`.
- **No parameters**.

In both cases, the method can be **static or instance**. When multiple candidates exist, the launcher applies this order:

1. Select **`main(String[])`** if present.
2. Only if no such form exists, select **`main()`**.
3. **After** selection, if `static`, invoke directly; if **instance**, instantiate an object of the initial class and invoke the method.

**There is no “static beats instance” rule prior to parameter matching.** Therefore, `void main(String[] args)` can **beat** `static void main()`.

### 7.1. Decision Flowchart

```mermaid
flowchart TD
    A["Launcher receives initial class / compact source"] --> B{"Has candidate void main(String[] / String...)?"}
    B -->|"Yes"| C["Select main(String[])"]
    B -->|"No"| D{"Has candidate void main()?"}
    D -->|"Yes"| E["Select main()"]
    D -->|"No"| F["Error: no launchable main"]
    C --> G{"Is selected method static?"}
    E --> G
    G -->|"Yes"| H["Invoke static main"]
    G -->|"No"| I["Create instance via no-arg constructor"]
    I --> J["Invoke instance main"]
```

**Note:** the diagram simplifies inherited candidates, class initialization, and class-loading errors; the core selection rules above remain accurate on JDK 25–27. Signature selection does not depend on the actual number of arguments passed.

### 7.2. Two Instance Methods With the Same Name: `String[]` Wins

File `ChooseInstance.java`:

```java
void main() {
    IO.println("main() không tham số");
}

void main(String[] args) {
    IO.println("main(String[]) được chọn; count=" + args.length);
}
```

Run both cases:

```bash
java ChooseInstance.java
java ChooseInstance.java one two
```

Respective outputs:

```text
main(String[]) được chọn; count=0
main(String[]) được chọn; count=2
```

**Even with zero arguments, `main(String[])` is chosen** because method selection is based on **candidate signatures**, **not on `args.length`**.

### 7.3. `static main()` vs. Instance `main(String[])`: Instance Wins

File `ChooseMixed.java`:

```java
static void main() {
    IO.println("static main() không được gọi");
}

void main(String[] args) {
    IO.println("instance main(String[]) được chọn");
}
```

```bash
java ChooseMixed.java x y
```

Output:

```text
instance main(String[]) được chọn
```

This is a counterexample to the misconception **“the JVM always prioritizes static main”**. The new JDK 25 rule selects **by parameters first**.

### 7.4. `static main(String[])` vs. Instance `main()`: Static Chosen Due to Parameter

File `ChooseStatic.java`:

```java
static void main(String[] args) {
    IO.println("static main(String[]) được chọn");
}

void main() {
    IO.println("instance main() không được gọi");
}
```

```bash
java ChooseStatic.java
```

Output:

```text
static main(String[]) được chọn
```

This scenario **does not prove static has higher priority**; it only proves the **`String[]` pattern takes precedence**. Both `ChooseMixed.java` and `ChooseStatic.java` must be understood together.

### 7.5. Summary Table of Valid Pairs

| What Methods Does a Class Have? | Candidate Selected by Launcher | Why? |
|---|---|---|
| `void main()` | Instance `main()` | Only parameterless form exists. |
| `void main(String[])` | Instance `main(String[])` | Only array form exists. |
| `static void main()` | Static `main()` | Only parameterless form exists. |
| `static void main(String[])` | Static `main(String[])` | Only array form exists. |
| `void main()` + `void main(String[])` | Instance `main(String[])` | Array prioritized. |
| `static void main()` + `void main(String[])` | Instance `main(String[])` | Array wins even though the other method is static. |
| `static void main(String[])` + `void main()` | Static `main(String[])` | Array prioritized. |
| `static void main(String[])` + `static void main()` | Static `main(String[])` | Array prioritized. |
| `void main(String[])` + `void main(String...)` | **Compile error** | Duplicate signature. |

**Do not declare multiple `main` methods in new programs unless demonstrating this rule.** Overloading may be valid, yet easily confuses readers over which method runs; in production, keep **one clear entry point**.

## 8. Instance `main` Differs From Static `main` in Object Lifecycle

**Static** methods belong to the class, so the launcher calls them **without instantiating an object to invoke the method**. **Instance** methods are invoked on a **created object**; constructors and instance-field initializers run during instantiation.

### 8.1. Compact Source Has a Default Constructor

File `LifecycleCompact.java`:

```java
int instanceNumber = setup();

int setup() {
    IO.println("Khởi tạo instance field");
    return 7;
}

void main() {
    IO.println("main đọc field: " + instanceNumber);
}
```

```bash
java LifecycleCompact.java
```

Output:

```text
Khởi tạo instance field
main đọc field: 7
```

**Explanation:** the object is instantiated before instance `main()` runs, so `instanceNumber` is initialized first. In a compact source file, **explicit constructors cannot be declared**; only the compiler-supplied no-argument constructor exists.

### 8.2. Ordinary Classes Also Have Instance `main` — and User-Written Constructors

File `NamedApp.java`:

```java
class NamedApp {
    private final String greeting;

    NamedApp() {                         // non-private no-arg constructor
        greeting = "Xin chào từ constructor";
        System.out.println("constructor chạy");
    }

    void main(String[] args) {          // instance method
        System.out.println(greeting);
        System.out.println("argc=" + args.length);
    }
}
```

Run on JDK 25+:

```bash
java NamedApp.java a b
```

Output:

```text
constructor chạy
Xin chào từ constructor
argc=2
```

This is an **ordinary/named class** because `class NamedApp` is explicit. Even without `public static`, the Java launcher can select **instance main** from JDK 25+, instantiate it with an **accessible no-argument constructor**, and call `main(args)`.

**Do not extrapolate from this example that the launcher passes CLI arguments into the constructor**: the constructor is always invoked **with zero arguments**. If an instance must be configured via args, parse them inside `main(String[])` or pass args to a helper/factory managed by the program's own code.

### 8.3. Why Not Use a `private` Constructor for a Named Instance `main`?

If a named class only has a `NamedApp(String config)` constructor, the launcher has no way to instantiate it because there is no **no-arg constructor**. If the sole constructor is `private NamedApp()`, exact runtime details varied between JDK 25 and JDK 27; **do not use this pattern** as a portable entry point across JDKs.

**Current recommendation:** when intentionally using a named **instance main**, provide a **non-private no-argument constructor**, whose initialization has no dangerous side effects. If the class requires parameterized constructors (dependency injection, config), use **static main** as a composition root to build the object under an explicit contract.

### 8.4. Practicing a Static Entry Point to Manage Initialization Yourself

File `ServiceBootstrap.java`:

```java
public class ServiceBootstrap {
    private final String mode;

    private ServiceBootstrap(String mode) {
        this.mode = mode;
    }

    public static void main(String[] args) {
        String mode = args.length == 0 ? "dev" : args[0];
        ServiceBootstrap app = new ServiceBootstrap(mode);
        app.run();
    }

    private void run() {
        System.out.println("Running mode=" + mode);
    }
}
```

This **remains valid modern Java code**; do not replace every `public static void main(String[])` with instance main merely because of the new syntax. A static entry point is often helpful for apps needing **dependency injection, application lifecycle management, logging/tracing, and controlled cleanup**.

## 9. How to Run: Source-File Mode and Precompiling to Class Files

### 9.1. Source-File Mode: `java File.java`

For compact source:

```bash
java HelloArgs.java Alice "Da Nang"
```

Launcher workflow: takes the source file, compiles it in memory using the running JDK's compiler, finds the initial class, and invokes main per Section 7 rules. **No need to run `javac` first**; by default it does not write `.class` into the same directory when launching the source file directly.

The strings `Alice` and `Da Nang` after the source filename are **program arguments**. When passing JVM/launcher command-line options, put them **before** the source filename:

```bash
# -D is parsed as a JVM option when placed BEFORE the source file.
java -Dapp.env=demo HelloArgs.java alpha

# After the filename, this token becomes an app argument,
# NOT a way to set a JVM property:
java HelloArgs.java -Dapp.env=demo
```

If an application must treat `--help`/`--version` as **its own arguments**, the parser lives inside `main(String[])`, not automatically passed to the Java launcher's options.

### 9.2. Precompile With `javac`, Run by Class Name

From a clean practice directory:

```bash
javac --release 25 HelloArgs.java
java HelloArgs one two
```

**`--release 25`** requires a **JDK 25 or newer** compiler, locking source level, available platform APIs, and target bytecode to Java 25. If running JDK 27 while building an app targeting **JDK 25 LTS**, setting `--release 25` catches accidental use of APIs introduced only in 26/27.

In current JDK compilers, compiling the compact file `HelloArgs.java` generates a corresponding class for the launcher to run under the file's base name. **The implicit class's name is an implementation detail for compiling/running**, not a type a programmer can expose as public API or reference via `new HelloArgs()` from Java source.

### 9.3. Do Not Confuse `--release` With `--source`

| Task | Command Pattern | Function |
|---|---|---|
| Run source code directly with current JDK | `java HelloArgs.java foo` | Uses launcher compiler; does not emit class files next to source by default. |
| Force source-file mode to use Java 25 platform | `java --source 25 HelloArgs.java foo` | When supported by newer JDK launcher, selects Java 25 source/API level for the source file. |
| Emit class files targeting Java 25 | `javac --release 25 HelloArgs.java` | Compiles checking Java 25 source/APIs and bytecode for target 25. |
| Run compiled class | `java HelloArgs foo` | Loads compiled class from classpath, **does not recompile source**. |
| Enable Java 23 preview for new files | **Not recommended** | JEP 512 is final in JDK 25; preview is unnecessary. |

When using Maven/Gradle for multi-module projects, configure the **Java toolchain and target release** in the build rather than depending on whichever JDK a personal machine happens to select. Do not confuse `--source 25` in the *source-file launcher* with `--release 25` in *javac*, even though both relate to source/API constraints.

### 9.4. Filenames, Packages, and Directories

Place compact source files in a clear path such as `examples/HelloArgs.java`. It **has no package declaration** and must not be used as a public library with its own type name. If the project needs `package com.example;`, standalone test sources, reusable classes, and module descriptors, **switch to an ordinary class** and appropriate build tooling.

**Do not think of `java HelloArgs.java` as a shell script that “skips the Java compiler”.** It still **compiles Java source** and can report compile errors; the compiler is simply invoked through the Java launcher.

## 10. Access, Parameters, Return Type: What Makes a *Launchable `main`*?

Starting in Java 25, the Java Language Specification allows more entry-point forms than before. Basic candidate conditions:

| Form | Valid? | Explanation |
|---|---|---|
| `void main()` | **Yes** | Instance, package-private, no parameters. |
| `void main(String[] args)` | **Yes** | Instance, package-private, receives argument array. |
| `void main(String... args)` | **Yes** | Varargs equivalent to `String[]`. |
| `static void main()` | **Yes** | Static, no parameters. |
| `static void main(String[] args)` | **Yes** | Static, receives argument array. |
| `public void main()` | **Yes** | Instance, public. |
| `protected void main(String[] args)` | **Yes** | Instance, protected. |
| `private void main()` | **No** | `private` does not create a launcher candidate. |
| `int main()` | **No** | Wrong return type; launcher requires `void`. |
| `String main(String[] args)` | **No** | Also does not return `void`. |
| `void main(String name)` | **No** | A single `String` is not a `String[]` array. |
| `void main(int[] numbers)` | **No** | Wrong array element type. |
| `void main(String[] args, int count)` | **No** | Two parameters is not a launcher-selectable signature. |
| `void main(String[] args) throws Exception` | **Yes** | `throws` clause does not disqualify launchability. |

**Distinguish Java compilation from launch:** a named class can contain a `private void main()` or `int main()` as a valid internal method if the Java code is legal, yet the **Java launcher does not treat them as entry points**. In compact source, the compiler additionally requires **at least one launchable `main`**, so a file containing only `int main()` or `private void main()` fails at compile time.

### 10.1. Valid `throws` Example

File `ThrowingMain.java`:

```java
void main(String[] args) throws Exception {
    if (args.length == 0) {
        throw new IllegalArgumentException("Cần ít nhất một đối số");
    }
    IO.println(args[0]);
}
```

```bash
java ThrowingMain.java ok
# ok

java ThrowingMain.java
# Fails with IllegalArgumentException (non-zero exit).
```

The launcher can invoke a `main` with a `throws` clause. **An unhandled exception causes the program to fail**; do not confuse a method being selectable as launchable with a guarantee of succeeding on every input.

### 10.2. Do Not Use `private main` in a CLI

File `PrivateMain.java` (intentionally illustrates a launch-step failure):

```java
class PrivateMain {
    private void main() {
        System.out.println("Không được launcher gọi");
    }
}
```

This **can compile as a normal Java class**, because a private method named `main` is not illegal by itself. However, running:

```bash
javac --release 25 PrivateMain.java
java PrivateMain
```

will fail because there is **no non-private `main` candidate**. **Do not fix by adding `--enable-preview`**; change the access modifier or add a valid `main`.

### 10.3. Named Class Constructor Is a Separate Condition

File `NeedsDependency.java` (runtime failure counterexample):

```java
class NeedsDependency {
    NeedsDependency(String config) {
        System.out.println(config);
    }

    void main() {
        System.out.println("Ready");
    }
}
```

The Java code can **compile** with `javac --release 25`, but the launcher needs an instance to call `main()` while the class **only has a constructor taking `String`**. Hence there is **no no-argument constructor** for the launcher to call and the program fails to start.

**Proper fix:** add a non-private no-arg constructor with valid initialization, **or** switch to a `static main(String[])` entry point and pass `config` to the constructor yourself.

## 11. `java.lang.IO` and Automatic Imports in Compact Source Since JDK 25

Earlier examples used `IO.println(...)` instead of `System.out.println(...)`. `java.lang.IO` is a **standard** class starting in JDK 25. Two things to remember:

1. **`IO` belongs to package `java.lang`**, implicitly imported like other common Java classes (e.g., `String`, `Math`).
2. **Static methods of `IO` are not auto-imported**. Calling bare `println("text")` **is invalid** in compact source unless you explicitly static-import it or define a helper of the same name.

Valid example on JDK 25+:

```java
void main() {
    IO.println("Đúng: IO.println");
    System.out.println("Đúng: System.out.println");
}
```

Intentionally invalid example (do not run as main sample code):

```java
void main() {
    println("Sai nếu chưa import static java.lang.IO.println");
}
```

### 11.1. If You Want to Call `println` Without a Prefix

File `ExplicitStaticImport.java`:

```java
import static java.lang.IO.println;

void main() {
    println("Có static import tường minh nên hợp lệ");
}
```

This is standard Java syntax, not a special requirement of compact source. In introductory lessons, **`IO.println(...)` is more transparent** because readers see the class owning the method.

### 11.2. Reading One Console Line in `main()`

File `ReadName.java`:

```java
void main() {
    String name = IO.readln("Nhập tên: ");
    if (name == null || name.isBlank()) {
        System.err.println("Không có tên hợp lệ.");
        return;
    }
    IO.println("Xin chào, " + name.strip() + "!");
}
```

```bash
java ReadName.java
```

An interactive user types one line and presses Enter; the example checks `null` to handle EOF. **Do not put an `IO.readln` example into a CI step without stdin** unless supplying input/timeouts, as the program may block waiting for user input.

For apps needing to read large datasets, handle specific encodings, file/network resources, or asynchronous I/O, continue using **`BufferedReader`, `Files`, NIO, and appropriate libraries**; `IO` is a simple console utility, **not a replacement for all of java.io/java.nio**.

### 11.3. Automatic Imports From `java.base`

A compact source file benefits from `java.base` module import, allowing names like `List`, `Map`, and `Stream` **without explicit imports**:

File `ListCompact.java`:

```java
void main() {
    List<String> names = List.of("An", "Bình", "Chi");
    IO.println(names);
}
```

```bash
java ListCompact.java
```

This is the official behavior tied to JEP 512, closely equivalent to `import module java.base;` — module import syntax also became final in **JDK 25** under [JEP 511](https://openjdk.org/jeps/511). **Do not infer that every class across all installed modules is auto-imported**: this feature applies to **exported packages of `java.base`**, and does not pre-import application or third-party libraries.

**Production advice:** in named classes/public APIs with many dependencies, use explicit imports when they reduce ambiguity and make code review clearer. Compact source is a convenience, **not a reason to delete all imports in large systems**.

## 12. Source-File Arguments and JVM Options: Easy-to-Miss CLI Bugs

Place two commands side by side:

```bash
java -Dapp.env=stage HelloArgs.java --user "Mai Lan"
java HelloArgs.java -Dapp.env=stage --user "Mai Lan"
```

In the first command, `-Dapp.env=stage` is interpreted by the Java launcher as a **JVM system property**; the tokens after `HelloArgs.java` go into `String[] args`: `--user` and `Mai Lan`. In the second command, `-Dapp.env=stage` is merely a **program argument**, setting no system property.

### 12.1. Arguments With Spaces, Empty Strings, and Paths

| Invocation | Values Seen in `args` | Things to Keep in Mind |
|---|---|---|
| `java HelloArgs.java alpha beta` | Two elements `alpha`, `beta`. | Shell splits by tokens. |
| `java HelloArgs.java "alpha beta"` | One element `alpha beta`. | Quotes group tokens. |
| `java HelloArgs.java ""` | One **empty string** element. | `args.length == 1`, `args[0].isEmpty()` is `true`. |
| `java HelloArgs.java 2 10` | Two strings `"2"`, `"10"`. | Does not auto-parse integers. |
| `java HelloNoArgs.java a b` | `main()` method receives no array. | No `args` variable is generated in the method. |
| `java HelloArgs.java --help` | One element `"--help"`. | Application parses `--help` itself. |

**OS differences:** Bash, Zsh, PowerShell, and Windows CMD have their own quoting/escaping rules for quotes, backslashes, and wildcards. Always **test commands on the real shell** and use array-based process APIs when spawning subprocesses from another program to prevent quote/command-injection bugs.

### 12.2. Do Not Turn CLI Arguments Into Secrets in Logs

Avoid writing:

```java
void main(String[] args) {
    IO.println(java.util.Arrays.toString(args)); // Demo only, do not log real tokens.
}
```

if the application receives passwords, API tokens, or personal data via command line. Command-line arguments can be observed by OS/process monitoring or logs. Use a **platform-managed secret provisioning model**, and do not print raw `args` in production diagnostics.

### 12.3. A Safer CLI Parsing Demo

File `GreetingCli.java`:

```java
void main(String[] args) {
    if (args.length != 1 || args[0].isBlank()) {
        System.err.println("Usage: java GreetingCli.java <name>");
        System.exit(2);
    }
    IO.println("Xin chào, " + args[0].strip() + "!");
}
```

```bash
java GreetingCli.java "Lê Mai"
# Xin chào, Lê Mai!

java GreetingCli.java
# Usage + exit code 2.
```

**Test design:** test argc = 0, = 1, > 1; blank names, Unicode, and policies to prevent injection into OS commands or SQL if the data is used downstream. **Do not** concatenate `args` strings into a shell command and execute it without proper API-level escaping/sanitization.

## 13. Growing From Compact Source to Named Class as the Program Expands

Compact source aids onboarding, but when there are multiple files, layers, packages, plugins, test suites, and public interfaces, **ordinary classes** remain the appropriate structure.

**Initial compact version**, file `BudgetSmall.java`:

```java
long base = 100;

void main(String[] args) {
    long extra = args.length == 0 ? 0 : Long.parseLong(args[0]);
    IO.println("Total = " + (base + extra));
}
```

**Named class version**, file `BudgetApp.java`:

```java
package example.cli;

public final class BudgetApp {
    private final long base;

    public BudgetApp(long base) {
        this.base = base;
    }

    public static void main(String[] args) {
        long extra = args.length == 0 ? 0 : Long.parseLong(args[0]);
        BudgetApp app = new BudgetApp(100);
        System.out.println("Total = " + app.total(extra));
    }

    public long total(long extra) {
        return Math.addExact(base, extra);
    }
}
```

**Why a static entry point in the later version?** It makes **CLI entry → parse → instantiate object with required args → call business logic** explicit. The `total(...)` logic is now easy to unit test independently, without relying on how the launcher constructs an implicit instance. The named class also has a package so other components can import it.

**Static is not mandatory:** if a named class has an appropriate no-arg constructor and startup needs no constructor-injected dependencies, an instance `main(String[])` remains valid. Base the decision on **architecture/readability/testability**, not on syntax novelty.

### 13.1. Testing Logic Independently of the Entry Point

Ideally **argument parsing** and **business logic** are separated:

- `main(String[])`: checks argument count, parses data, decides error/exit codes.
- `BudgetApp.total(long)`: computes the sum with an explicit contract; tests invoke the method directly.
- `BudgetApp(long)`: manages object state/dependencies.
- CI: runs unit tests with edge cases (0, negative numbers, overflow), plus a CLI smoke test.

**Do not put all business logic inside `main()` just because compact source makes files short**. A compact program is a learning entry point, not advice to write monolithic code.

### 13.2. Packages/Modules and Implicit Class Names

With compact source, the implicit class is always in the unnamed package; you **do not put** `package example.cli;` inside the same compact source file. When needing a named package or public API library, move the code into `class BudgetApp` at the matching path:

```text
src/main/java/example/cli/BudgetApp.java
```

From the project root directory, a non-modular project can compile manually:

```bash
javac --release 25 -d out src/main/java/example/cli/BudgetApp.java
java -cp out example.cli.BudgetApp 50
```

Output:

```text
Total = 150
```

This is a packaged named class with a CLI, **no longer a compact source file**. `-cp out` tells the launcher where to find the compiled class by fully-qualified name.

## 14. Testing the `main()` / `main(String[])` Pair With a Real CLI

To prove **which method the launcher calls**, do not rely on guesswork. Use an integration sample runnable from the terminal.

### 14.1. File `MainSelectionLab.java`

```java
void main() {
    IO.println("SELECTED=no-args");
}

void main(String[] args) {
    IO.println("SELECTED=args");
    IO.println("COUNT=" + args.length);
    for (int i = 0; i < args.length; i++) {
        IO.println("ARG" + i + "=" + args[i]);
    }
}
```

Run twice:

```bash
java MainSelectionLab.java
java MainSelectionLab.java alpha "beta gamma"
```

**Expected** output for the first run:

```text
SELECTED=args
COUNT=0
```

**Expected** output for the second run:

```text
SELECTED=args
COUNT=2
ARG0=alpha
ARG1=beta gamma
```

If output shows `SELECTED=no-args`, the result **does not match** the launch protocol specified for JDK 25–27, and you must verify **which JVM is running, which source is running, and whether stale compiled classes exist**. Do not conclude the OS selects overloads based on argument count.

### 14.2. Experiment: Removing `main(String[])`

In a test copy of the lab, temporarily **delete the parameterized method**, keeping:

```java
void main() {
    IO.println("SELECTED=no-args");
}
```

When running `java MainSelectionLab.java x y`, the program still prints **`SELECTED=no-args`**; it is not rejected by the launcher for having arguments when the entry point takes no parameters. From this, distinguish two facts:

- **With `String[]`** → the launcher supplies the arguments array when that method is selected.
- **Without `String[]`** → the method runs with **zero formal parameters**; CLI arguments present on the command line **do not automatically flow into logic**.

### 14.3. Bash Assertions for Key Cases

Example shell script a learner can create **in a separate lab directory** (not an auto-generated STEP 4 file):

```bash
#!/usr/bin/env bash
set -euo pipefail

# Run from the directory containing MainSelectionLab.java on JDK 25+.
actual="$(java MainSelectionLab.java)"
expected="$(printf 'SELECTED=args\nCOUNT=0')"
test "$actual" = "$expected"

actual="$(java MainSelectionLab.java alpha "beta gamma")"
expected="$(printf 'SELECTED=args\nCOUNT=2\nARG0=alpha\nARG1=beta gamma')"
test "$actual" = "$expected"

echo "Main selection smoke tests: PASS"
```

**Do not treat `echo PASS` by itself as a test.** This is a smoke test comparing actual stdout against expected stdout. In formal CI, record exit codes, JDK build, and stderr, add exception/edge-case tests, and avoid storing sensitive user argument data.

### 14.4. Using JUnit as the Program Grows

A compact source file may suffice for a lesson, but to test **business logic** long-term, place logic in a **named class** with methods returning values and test with JUnit Jupiter or your existing framework. **There is no need** to spin up a JVM per simple addition just to unit test. Distinguish:

| Testing Layer | What Is Tested? | Example |
|---|---|---|
| **Unit** | Logic independent of launcher. | `BudgetApp.total(50) == 150`. |
| **CLI integration** | Entry point chosen and arguments reach the right method. | `java MainSelectionLab.java foo` prints `COUNT=1`. |
| **Negative launch** | Invalid signature/access/constructor rejected. | `private main`, constructor lacking no-arg. |
| **Compatibility** | Does it run on the minimum JDK? | Compile target 25, run on JDK 25 and JDK 27. |

**JUnit is not bundled in the JDK.** When using it, declare and pin the appropriate dependency/version, and let Maven/Gradle/test runners execute tests. This lesson does not require adding libraries merely to test launch rules.

## 15. Negative Test Matrix: Is the Error From the Compiler or Launcher?

The following examples are **intentional counterexamples**. Do not copy them into demo files expected to run successfully.

| Case | Source Pattern | Expected Failure Point | Fix |
|---|---|---|---|
| N1 | Compact file with only `void help()`. | **Compiler**: compact source lacks launchable main. | Declare `void main()` or `void main(String[])`. |
| N2 | Compact file with only `int main()`. | **Compiler**: return type is not void; no valid main. | Change return type to `void`. |
| N3 | Compact file with only `private void main()`. | **Compiler**: private method is not launchable. | Remove `private`. |
| N4 | Compact file with `package example;`. | **Compiler**: implicit class must be in unnamed package. | Use a named class when needing a package. |
| N5 | Named class with only `private void main()`. | **Launcher** finds no candidate, though source may compile. | Use an appropriate non-private main. |
| N6 | Named class with instance main but only parameterized constructor. | **Launcher** cannot instantiate object. | Add non-private no-arg constructor or static bootstrap. |
| N7 | Both `main(String[])` and `main(String...)` in same class. | **Compiler**: duplicate signature. | Keep only one form. |
| N8 | `main(String[] args)` accesses `args[0]` when empty. | **Runtime** `ArrayIndexOutOfBoundsException`. | Check `args.length` first. |
| N9 | Calling `Integer.parseInt("abc")`. | **Runtime** `NumberFormatException`. | Validate/parse and handle errors. |
| N10 | `java HelloCompact.java` on JDK < 25 without preview. | **Compiler/source launcher** rejects non-final feature. | Use JDK 25+ with final source; do not advise preview as long-term fix. |
| N11 | Bare `println(...)` in JDK 25+ compact source without import. | **Compiler** cannot find method. | Use `IO.println(...)` or explicit static import. |
| N12 | `java HelloArgs` before compiling to `.class`. | **Launcher** cannot find class. | Use `java HelloArgs.java` or compile then run class. |

### 15.1. Why Distinguish the Stage Where Failure Occurs?

- **Compile error** occurs when source violates Java compiler grammar/API/semantics; **no usable class file** is produced by that build.
- **Launcher error** can occur on a **validly compiled class** whose entry point/constructor/classpath is unsuitable.
- **Application runtime error** occurs **after the launcher calls main**: e.g., empty array, parse failure, IO exception, or business logic failure.

**Do not use `--enable-preview` as a “band-aid” for every error.** That flag only enables **preview features of that exact JDK version** when actually used. Final JDK 25+ compact source and instance main **need no flag**.

### 15.2. `private` Constructor Behavior Changing Across Runtime Versions

Specific behaviors around a **private no-arg constructor** on named classes differed between JDK 25 and JDK 27 when launching instance main. Do not teach exploiting an incidental behavior of one vendor build as a **stable Java SE contract**. Practical rules **across all target JDKs**:

1. For a named instance main, **make the no-arg constructor non-private**.
2. If the class has a private constructor to protect a factory/singleton, keep **static `main(String[])`** and construct the object via the intended factory.
3. Test the launcher on the **actual target JDK vendor/build**, not just by running `javac`.

With compact source, the implicit class **automatically gets a no-arg constructor**; source authors cannot declare a constructor for the implicit class by name, keeping this branch simpler.

## 16. Compatibility: Final Does Not Mean Code Runs on Every JDK

| Component | Minimum JDK / Status | Points to Remember |
|---|---|---|
| `public static void main(String[] args)` | Exists since classic Java; remains standard choice. | Broadly compatible and especially suited as a bootstrap. |
| Launchable instance `void main()` | **Final from Java 25**. | If targeting releases older than 25, do not write as a standardized feature. |
| Launchable instance `void main(String[] args)` | **Final from Java 25**. | The JVM runtime must also support the new launch rules. |
| Compact source file without `class` | **Final from Java 25**. | Implicit class in unnamed package/module. |
| `java.lang.IO` | **Java 25**. | Not in JDK 23 final APIs; class/package name differs from old preview. |
| Auto-import `java.base` for compact source | **Final from Java 25**. | Does not arbitrarily import third-party classes. |
| JDK 23 / JEP 477 | **Third Preview in JDK 23**. | Historical origin only; do not teach new deployments via old preview flags. |

### 16.1. Class-File Major Version

JDK 25 targeting Java 25 normally emits class files with **major version 69**, while JDK 27 targeting Java 27 emits **major version 71**. If code uses `--release 25`, even when compiled on JDK 27, target class files still correspond to version **69**, though actual APIs and startup behavior should be tested on runtime 25.

```bash
javac --release 25 HelloArgs.java
javap -verbose HelloArgs.class
```

In `javap` output, look for `major version: 69`. This lesson **does not rely on the implicit class's class name being an importable API**; `HelloArgs` here is solely the file/class artifact name used by the compiler/launcher to execute.

**Do not apply Java 23 preview checks (`minor = 65535`) to JDK 25 final source.** When using the finalized feature, `--enable-preview` is unnecessary and there is no preview-marked binary to distribute for this feature.

### 16.2. Do Not Confuse Source Compatibility With Runtime Compatibility

Practice distinguishing three questions:

1. **Does source compile?** Does the compiler recognize compact syntax and instance main; do APIs from the Java target exist?
2. **Can the binary run?** Does the JVM support the class file version and entry-point style? For instance, runtimes prior to 25 lack the final instance-main contract.
3. **Does the program run correctly?** Are arguments/constructors/logic/IO all valid against real inputs?

A build tool reporting “compile PASS” is **not enough** to verify the shell entry point works. For production CLIs, include a **smoke test invoked via the exact launcher command that will be packaged or deployed**.

### 16.3. Java 23 Preview: Only for Reading Legacy Code

In a 2024 repository, you might encounter:

```bash
# Historical JDK 23 third preview illustration; NOT recommended for new code.
javac --enable-preview --release 23 Example23.java
java --enable-preview Example23
```

Treat that as a **migration signal**:

- Check whether code uses `println(...)` without `IO.` from the old preview.
- Update to `IO.println(...)` or `System.out.println(...)`.
- Recompile with **`javac --release 25`** or a supported target, **without adding preview flags if only using JEP 512 final**.
- Re-run smoke tests on the target JDK, checking command-line args, overload selection, and constructors.
- Do not take `.class` files built with JDK 23 preview expecting an option on JDK 27 to make them compatible.

If the application also uses **another preview feature** in JDK 27, that feature may require `--enable-preview` separately, but **it is not a requirement of compact source/instance main**.

## 17. CI/CD and Managing Small Projects

### 17.1. Practical Test Matrix

| Job | Command / Target | PASS Goal |
|---|---|---|
| **Toolchain check** | `java --version`, `javac --version` | JDK 25+ and vendor/build matching policy. |
| **No-args compact** | `java HelloNoArgs.java a b` | Runs despite arguments, does not read them automatically. |
| **Args compact** | `java HelloArgs.java alpha "beta gamma"` | `args.length=2`, preserves space inside second argument. |
| **Varargs entry** | `java VarargsMain.java x y` | `String...` receives 2 values. |
| **Overload selection** | `java ChooseInstance.java` | Selects `String[]` method even when argc = 0. |
| **Mixed static/instance** | `java ChooseMixed.java x` | Selects instance `main(String[])` over static `main()`. |
| **Instance constructor** | `java NamedApp.java a b` | Constructor runs before instance `main`. |
| **Bad input** | `java AddNumbers.java ten 5` | Exits nonzero, clear parse error, prints no bogus result. |
| **Compiled target** | `javac --release 25 ...` and `java ClassName` | Runs on JDK 25 and JDK 27 runtimes per matrix. |
| **Production API unit** | Build tool/test runner with named class | Business logic separated from startup tested independently. |

### 17.2. Minimal Bash Smoke Suite

Learners can create `verify-main.sh` in **a directory containing the exact demo files**:

```bash
#!/usr/bin/env bash
set -euo pipefail

java --version

# Each run recompiles source in memory, independent of old .class files.
actual="$(java HelloNoArgs.java alpha)"
test "$actual" = "Hello từ instance main()!"

actual="$(java HelloArgs.java one "two words")"
expected="$(printf 'Số đối số = 2\nargs[0] = one\nargs[1] = two words')"
test "$actual" = "$expected"

actual="$(java ChooseMixed.java anything)"
test "$actual" = "instance main(String[]) được chọn"

# Failing command must return nonzero, not just print a message.
if java AddNumbers.java ten 5 >/dev/null 2>&1; then
    echo "FAIL: invalid integer must be rejected" >&2
    exit 1
fi

echo "MAIN CONTRACT SMOKE TESTS: PASS"
```

**Do not enable shell scripts by automatically running commands inside the STEP 4 workspace**; this is **instructional content**. When used in CI, add timeouts for programs that might block, clean workspaces, record version/hardware, and fail the job immediately if any assertion fails.

### 17.3. Automating Source Builds Instead of Carrying Old Preview JDKs

For projects on GitHub Actions/GitLab/Jenkins, you should:

1. Pin the **JDK vendor and major release** in the CI toolchain.
2. Configure **`--release 25`** or the corresponding minimum supported runtime.
3. Do not enable `--enable-preview` repository-wide merely because 2024 lessons mentioned Java 23.
4. Run unit tests for **named modules/library components**, and CLI smoke tests for entry classes.
5. Use tagged builds, test results, and source commits to reproduce docs/artifacts.
6. When updating the runtime, verify **launcher precedence and constructor assumptions**; do not infer solely from compiler version.

For critical **production CLIs**, maintain a clear startup point and error/exit-code handling path; compact source is great for teaching and experimentation, not mandatory for application architecture.

## 18. Troubleshooting: Identifying Errors and Fixes

| Symptom | Most Likely Cause | Action |
|---|---|---|
| JDK 23 reports `preview feature disabled` for `void main()` | JEP 477 was third preview in 2024. | Choose JDK 25+ to use **final** JEP 512, rather than making JDK 23 preview the new baseline. |
| `error: cannot find symbol: println` | `java.lang.IO` does not auto-import static methods in JDK 25+. | Change `println(...)` to `IO.println(...)`. |
| `error: cannot find symbol: IO` | Compiler/runtime < 25 or code using legacy package location. | Use JDK 25+ and standard `java.lang.IO`, or `System.out.println`. |
| `Error: Could not find or load main class HelloArgs` | Running `java HelloArgs` when class is uncompiled or classpath is wrong. | `java HelloArgs.java`, or `javac ...` then `java HelloArgs`. |
| No launchable main | Method has wrong return type, `private`, or wrong parameter count/type. | Use non-private `void main()` or `void main(String[]/String...)`. |
| `private void main()` valid in named class yet launcher won't run | Java class has a valid private member, but no **candidate**. | Change access, provide a launchable main. |
| Instance main fails with constructor needing `String` | Launcher instantiates object via **no-arg constructor**. | Provide non-private no-arg constructor, or use static bootstrap. |
| `main()` does not see `args` | Method declares no parameter, so no `args` variable exists. | Use `main(String[] args)` when CLI must accept arguments. |
| Both overloads exist yet `main()` is not called | `main(String[])` has higher precedence. | Keep only one entry point or rename helper method. |
| `args[0]` throws error | No arguments; empty array. | Check `args.length`, print usage. |
| `java HelloArgs.java "two words"` produces one element | Shell quote grouping. | Intended behavior; do not split space-containing strings unless required. |
| `java HelloArgs.java -Dfoo=bar` does not set property | Option placed **after** source file, becoming an app argument. | Put `-Dfoo=bar` **before** source file. |
| `main(String[] args)` receives numbers as text | CLI passes a `String` array. | Parse via `Integer/Long.parse...` and check errors/overflow. |
| Named class package works, yet compact source with `package` errors | Implicit class is placed in unnamed package. | Use a named ordinary class when a package/module is needed. |
| Code compiled on JDK 27 fails on JDK 25 with class version error | Emitted class major 71 without specifying target. | `javac --release 25` and test on real JDK 25. |
| Preview warnings/flags when porting 2024 code | Source/artifact still depends on legacy JEP 477 preview or another preview. | Migrate code to final JEP 512, check any other preview features independently. |
| Javadoc does not document implicit class as public API | Implicit class has no source name for other classes to import; entry point only. | Use named classes for public APIs and library docs. |
| `java --source 25` still reports syntax error | Actual source code is invalid or JDK does not support release/feature. | Check `java --version`, `javac`, code, and launcher diagnostics. |

**Diagnostic principle:** separate **Java compiler**, **launcher/constructor**, **program arguments**, and **business logic** errors. Do not mistakenly “fix” by turning on every JVM flag or copying legacy preview code.

## 19. Advanced Corner: `main` Candidates Can Be Inherited

Per [JLS 27 §12.1.4](https://docs.oracle.com/javase/specs/jls/se27/html/jls-12.html#jls-12.1.4), a `main` candidate can be **directly declared** or **inherited** in the initial class. Therefore, the `main` method name does not necessarily appear directly inside the launched class's file.

File `InheritedMain.java` (named classes, not compact source):

```java
class BaseMain {
    public void main(String[] args) {
        System.out.println("INHERITED ARRAY MAIN, count=" + args.length);
    }
}

class InheritedMain extends BaseMain {
    void main() {
        System.out.println("LOCAL NO-ARGS MAIN");
    }
}
```

On JDK 25–27, learners can compile and launch:

```bash
javac --release 25 InheritedMain.java
java InheritedMain hello
```

Output **per selection rules**:

```text
INHERITED ARRAY MAIN, count=1
```

**Explanation:** `InheritedMain` inherits `main(String[])` from `BaseMain`; even though it declares a local `main()`, the launcher still selects the array candidate first. This can be surprising if a library/base class accidentally introduces a method with a launchable signature.

**Production guidance:** avoid building an entry-point system relying on inheriting and overloading methods named `main`. Better to keep an **explicit entry point** and use descriptively named helper methods. This is an advanced exercise for understanding the spec, not a pattern to replicate.

### 19.1. How Many Forms of `main` Are Accepted by Java 25?

Counting only independent choices:

- 3 valid access levels: **`public`, `protected`, package-private**.
- 2 forms: **`static` or instance**.
- 2 parameter variants: **none**, or **one `String[]` array**.

There are **3 × 2 × 2 = 12 forms** of launchable candidates. `String...` is **an alternative syntax for `String[]`**, **not** adding 6 new signatures. Methods that are `private` or return a non-`void` type do not count.

This explains why modern Java permits more entry-point forms than before, yet **flexibility does not compel using every variant**. In large team codebases, **`public static void main(String[])` remains easily recognizable** and appropriate.

## 20. Progressive Practice Exercises

### Exercise 1 — Parameterless Program

Write a compact file `HelloNoArgs.java` containing only `void main()` printing `Xin chào`. Run with JDK 25+, without preview flags. Prove the source file needs no explicit `class` declaration.

**Pass criterion:** `java HelloNoArgs.java` runs with exact output.

### Exercise 2 — Passing Arguments to an Instance Method

Write `void main(String[] args)` printing `args.length` and each `args[i]`. Run with three arguments, one containing a space.

**Pass criterion:** shell quotes preserve the multi-word argument inside a single element.

### Exercise 3 — No Arguments

Run a program with `void main(String[] args)` without passing anything. Then make the code read `args[0]` unchecked to observe the negative case in an experimental project.

**Pass criterion:** understand empty arrays and checking `args.length` before indexing.

### Exercise 4 — `String... args`

Change the signature from `String[] args` to `String... args` without altering business logic. Why does the CLI output stay the same? Try declaring both methods in the same class and note the compiler error.

**Pass criterion:** explain varargs/array share the same launcher signature.

### Exercise 5 — Two Instance Methods

Create a file with both `void main()` and `void main(String[])`, each printing a different message. Run with **0** and **2** arguments.

**Pass criterion:** `main(String[])` is chosen both times, regardless of `args.length`.

### Exercise 6 — Mixing Static and Instance

Create `static void main()` and `void main(String[])`. Predict which method is invoked before running.

**Pass criterion:** instance `main(String[])` beats static `main()`.

### Exercise 7 — Instance Lifecycle

Create a **named class** with a no-args constructor printing a message and an instance `main(String[])` reading a field initialized in the constructor.

**Pass criterion:** output proves the constructor runs before instance main; class compiles/runs on JDK 25+.

### Exercise 8 — No Suitable Constructor

A named class has only the constructor `App(String config)` and `void main()`. Does it compile? Can the launcher invoke it? Propose a fix.

**Pass criterion:** distinguish compiler from launcher; provide non-private no-args constructor or static bootstrap.

### Exercise 9 — Invalid Access Modifier

Compare `private void main()` in compact source vs. in a named class. If no other `main` exists, at which stage does the compiler/launcher report an error?

**Pass criterion:** compact requires a launchable main so compile fails; named class can compile yet launch fails.

### Exercise 10 — `java` vs. `javac` Commands

Run a compact file both ways: `java File.java` and `javac --release 25 File.java` then `java File`. Distinguish in-memory compilation from class files written to disk.

**Pass criterion:** understand both workflows, running on the same JDK release.

### Exercise 11 — Final `java.lang.IO`

Create source with `IO.println(...)`, then try replacing it with `println(...)` without static import. When is `import static java.lang.IO.println;` required?

**Pass criterion:** do not use Java 23 preview `java.io.IO` knowledge.

### Exercise 12 — Validated Summation

Build `AddNumbers.java` accepting exactly two arguments, parsing as `long`, and using `Math.addExact`. Test argc = 0/1/2/3, non-numeric input, and overflow.

**Pass criterion:** nonzero exit on invalid input, never silently printing wrong results.

### Exercise 13 — JVM Property vs. Program Argument

Compare `java -Dmode=test HelloArgs.java x` with `java HelloArgs.java -Dmode=test x`. Inspect with `System.getProperty("mode")` and `Arrays.toString(args)`.

**Pass criterion:** know JVM options go **before** filename, program arguments go **after** filename.

### Exercise 14 — Migrating From Java 23 Preview to Java 25+

A 2024 lecture used `--enable-preview` and `println("Hello")` in an implicitly declared class. Point out **two concrete changes** needed for the stable JDK 25+ style.

**Pass criterion:** remove preview flags, use standard `IO.println` or `System.out.println`.

### Exercise 15 — Converting to an Ordinary Class

Given a compact source with a field, helper method, and `void main(String[])`, convert it into a named class in package `example.cli` and add a unit test for the helper. Can instance main be retained?

**Pass criterion:** named instance main remains valid if an accessible no-args constructor exists; or use a static composition root to manage dependencies.

### Exercise 16 — Entry-Point Selection With Inheritance

Given class `BaseMain` with `public void main(String[])` and a subclass with `void main()`. Predict which method the launcher invokes when launching the subclass and explain per JLS.

**Pass criterion:** inherited candidate `main(String[])` beats local `main()`.

### Exercise 17 — Team Policy and Upgradeability

Design a checklist for a small CLI written in JDK 25 final: toolchain, signature, input validation, error codes, classpath, regression tests, and plan to migrate to packages/modules if needed.

**Pass criterion:** no reliance on JDK 23 preview; includes source-level compatibility and real smoke tests.

## 21. Guided Answers and Rubric

### 21.1. Quick Answers

| Exercise Group | Core Answer |
|---|---|
| **1–3** | `void main()` is valid, receives no args; `void main(String[])` receives array, argc=0 with no args, and must not read index 0 if empty. |
| **4–6** | `String...` and `String[]` share the same signature; array method is chosen before no-args regardless of static/instance. |
| **7–9** | Instance main needs an object/no-arg constructor; compact has default constructor; `private main` is not launchable. |
| **10–11** | `java File.java` compiles directly; `javac --release 25` creates class; `java.lang.IO` uses `IO.println` on JDK 25+. |
| **12–13** | Parse/validate arguments; `Math.addExact`; JVM options before source filename, program args after. |
| **14–15** | JEP 512 is final in JDK 25 so no preview flags; port IO to final, use named class for packages/APIs or DI. |
| **16–17** | Inherited `main(String[])` is prioritized; team policy includes smoke tests, release pinning, and clear lifecycle. |

### 21.2. Grading Rubric

| Criterion | Weight | Passing Standard |
|---|---:|---|
| **Version awareness** | 15% | Distinguishes JDK 23 preview from JDK 25+ final; IO uses proper package. |
| **Two instance main forms** | 20% | Writes and runs `main()` and `main(String[])`; understands args/varargs. |
| **Launcher precedence** | 20% | Correctly predicts overload with static/instance, argc 0/2. |
| **Object lifecycle / access** | 15% | Named class, no-arg constructor, non-private method, static bootstrap. |
| **CLI correctness** | 15% | Validation, quoting, error codes, no secret logging. |
| **Toolchain / testing** | 15% | Source-file mode, `--release 25`, CI smoke tests, compatibility. |

**Total: 100%.** Do not award full credit merely because a program compiles if the learner **has not verified** which `main` actually ran and whether arguments reached the right method.

## 22. Pre-Production Checklist for Compact Source

```text
[ ] Know Java 23/JEP 477 was only historical Third Preview.
[ ] Use JDK 25+ for final JEP 512 Compact Source Files and Instance Main Methods.
[ ] Do not enable --enable-preview if using only stable JEP 512.
[ ] Recorded JDK vendor, major/patch/build, and minimum runtime support.
[ ] Know compact file needs no class declaration, yet is still an implicit Java class.
[ ] Compact source lives in unnamed package/module; do not declare package.
[ ] Do not reference implicit class name as a public API to import/new.
[ ] Every compact source must have at least one launchable main.
[ ] If CLI needs no arguments, void main() is valid.
[ ] If CLI needs arguments, void main(String[] args) or String... args is valid.
[ ] A String[] never auto-converts values to int/long.
[ ] Do not read args[0] before checking args.length.
[ ] Know main(String[]) is selected before main() even when passing no args.
[ ] Know static/instance is handled after signature selection; static does not win by default.
[ ] Do not declare both main(String[]) and main(String...) in the same class.
[ ] main must return void and not be private; public/protected/package are allowed.
[ ] Instance main in named class has an explicit non-private no-arg constructor.
[ ] Use static bootstrap when parameterized constructors/dependency injection are needed.
[ ] On JDK 25+, call IO.println instead of println without static import.
[ ] Do not use JDK 23 preview java.io.IO as a newly recommended approach.
[ ] Understand java File.java differs from java File after javac builds the class.
[ ] When targeting Java 25, use javac --release 25 and test on real JDK 25 runtime.
[ ] Put JVM options (-D/--...) before source filename, app args after.
[ ] Quote arguments containing spaces properly per shell; do not split manually.
[ ] Have invalid input/overflow/exit-code tests for CLI.
[ ] Do not log secrets/raw arguments unsafely.
[ ] Source/file/JVM versions are pinned in CI and reproducible.
[ ] Have smoke tests for startup method/constructor/args selection.
[ ] Have a plan to convert compact program to named class as the project grows.
[ ] Broken code, historical previews, and negative fixtures are not accidentally shipped.
```

## 23. Visual Summary: Which Entry Point to Choose?

| Need | Syntax | When to Choose |
|---|---|---|
| Print result/fixed task, no CLI args needed | `void main()` in compact source | Exercises, demos, short programs, JDK 25+. |
| Read one or more CLI arguments | `void main(String[] args)` in compact source | Simple CLI, clear args parsing/validation. |
| Use varargs with identical semantics | `void main(String... args)` | Prefer `...` syntax; no distinct launch advantage. |
| Entry point inside named class, small state | `void main(String[] args)` in named class | Has suitable no-arg constructor, wants instance state. |
| Entry point builds service object with dependencies | `public static void main(String[] args)` | Large apps, DI/config, public tooling, legacy compatibility. |
| Both `main()` and `main(String[])` present | Launcher picks **`String[]`** | Only to understand overloads/legacy; avoid multiple entry points in production. |
| Only `private main` / `int main` / parameterized ctor | **Not a valid entry point** if no other candidate exists | Fix method/constructor rather than adding preview flags. |

### 23.1. Short Rule of Thumb

> **Array present → pick `main(String[])`; no array → pick `main()`. Once picked, `static` invokes directly, instance instantiates an object.**

This rule **does not change** whether the command line has 0 or 10 arguments. `main()` does not receive the array, yet still runs when the user passes command-line tokens.

## 24. Conclusion Applicable to Current Java

**Java 23** served as a **historical preview step** for *Implicitly Declared Classes and Instance Main Methods*. By **Java 25**, [JEP 512](https://openjdk.org/jeps/512) completed it into **Compact Source Files and Instance Main Methods** with concise forms like `void main()` and `void main(String[] args)`; these capabilities **continue to apply on JDK 27**. No preview/incubator options are needed to use this feature itself.

The two variants **with or without `String[]`** differ in the **interface for receiving program arguments**:

- **`void main()`** suits programs with no CLI argument requirements.
- **`void main(String[] args)`** suits programs needing to process command-line tokens, along with checks for count, type, value range, and errors.
- **`void main(String... args)`** is varargs syntax of the same array type, not an overload with separate precedence.

When both signatures coexist, **the launcher prioritizes `main(String[])`**, even if the no-args method is static and the array signature is instance. With instance main, the JVM/launcher needs to instantiate an object; an implicit class has a default constructor, while a named class needs a suitable no-argument constructor. **Do not confuse the validity of a Java method with the conditions for the Java launcher to select it.**

**Recommended practice in 2026**: use JDK 25 LTS or a vendor-supported JDK; learn compact source on short code; use `IO.println(...)` from final `java.lang.IO`; compile explicit targets with `--release` and run CLI smoke tests; when an application grows into a multi-module API/service, **migrate to named classes and an appropriate entry point**, rather than forcing everything into one compact source.

## 25. Official Documentation and Verification Sources

1. [OpenJDK — JEP 512: Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512) — feature finalized in JDK 25, standard syntax, and goal of reducing boilerplate.
2. [Oracle JDK 27 — Compact Source Files and Instance main Methods](https://docs.oracle.com/en/java/javase/27/language/compact-source-files-instance-main-methods.html) — implicit class, `void main()`, `void main(String[] args)`, I/O, automatic imports, source-file invocation, selection rules.
3. [Oracle JDK 25 — Compact Source Files and Instance main Methods](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html) — documentation of the initial final release, reference behavior when deploying on JDK 25 LTS.
4. [Java Language Specification SE 27 §12.1.4 — Invoke a main Method](https://docs.oracle.com/javase/specs/jls/se27/html/jls-12.html#jls-12.1.4) — candidate definition, access rights, return type, static/instance, and **`String[]` priority before no-args**.
5. [Java Language Specification SE 27 §8.1.8 — Implicitly Declared Classes](https://docs.oracle.com/javase/specs/jls/se27/html/jls-8.html#jls-8.1.8) — implicit class, unnamed package, constructor, member restrictions.
6. [Oracle JDK 27 — The java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — source-file mode, program arguments, options, class launch, `--source`.
7. [Oracle JDK 27 — The javac Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html) — `--release N`, source/API/bytecode targets, compiler diagnostics.
8. [Oracle JDK 27 — The javap Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javap.html) — inspect bytecode, major/minor class file versions after compilation.
9. [Oracle JDK 25 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html) — final JEP 512, `java.lang.IO`, and changes regarding `println`.
10. [Oracle JDK 27 — java.lang.IO API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/IO.html) — `IO.println`, `IO.print`, and `IO.readln`.
11. [OpenJDK — JEP 477: Implicitly Declared Classes and Instance Main Methods (Third Preview)](https://openjdk.org/jeps/477) — **JDK 23 preview** phase, for historical comparison only.
12. [Oracle JDK 23 — Implicitly Declared Classes and Instance Main Methods](https://docs.oracle.com/en/java/javase/23/language/implicitly-declared-classes-and-instance-main-methods.html) — syntax/changes that were JDK 23 preview, not for new production guidance.
13. [OpenJDK — JEP 495: Simple Source Files and Instance Main Methods (Fourth Preview)](https://openjdk.org/jeps/495) — JDK 24 phase prior to final.
14. [OpenJDK — JEP 511: Module Import Declarations](https://openjdk.org/jeps/511) — module import final in JDK 25, related to implicit `java.base` import in compact source.
15. [OpenJDK — JEP 458: Launch Multi-File Source-Code Programs](https://openjdk.org/jeps/458) — source-file launcher and growing small programs across multiple source files.
16. [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — LTS, vendor updates, and minimum runtime considerations for deployment.

> **STEP 4 Scope Limitation:** Files `HelloNoArgs.java`, `HelloArgs.java`, `ChooseMixed.java`, and similar names are **examples written in Markdown for learners to create themselves**; the worker **did not create additional source files in the workspace, has not run the compiler/JVM/smoke tests, and has not performed STEP 6 domain Content QA**. All outputs are **expected outputs requiring verification** with the target JDK/toolchain; QA and actual test execution occur separately.
