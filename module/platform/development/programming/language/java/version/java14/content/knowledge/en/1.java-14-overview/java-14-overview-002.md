# Relationship Between the Java Language, Standard Library, Tools, and JVM

When writing and running a Java program, we simultaneously rely on **language rules**, **standard library APIs**, **development tools in the JDK**, and the **JVM runtime environment**. These four concepts are closely related yet have distinct responsibilities. Distinguishing them properly helps explain why source code compiles, why an application runs or fails to run on a given machine, and which component to inspect when an error occurs.

This lesson belongs to the **Orientation** section of the Java 14 learning path; the concepts and examples below focus on mechanisms still used in modern Java development.

## 1. What is each component responsible for?

| Component | Nature and responsibility | Concrete examples |
|---|---|---|
| **Java language** | Set of rules for syntax, data types, expressions, statements, and program semantics. The compiler checks source code against these rules. | `class`, `int`, `if`, `for`, `new`, generic `<String>`, lambdas, method references, `try`/`catch` |
| **Java SE standard library** | Classes, interfaces, and APIs provided by Java SE to solve common tasks. These are APIs callable from Java code, distinct from language syntax. | `java.lang.String`, `System`, `java.util.List`, `java.time.LocalDate`, `java.nio.file.Files` |
| **JDK (Java Development Kit)** | Suite of tools and components needed for Java development: compiler, launcher, packaging/analysis tools, plus runtime and foundational libraries. | `javac`, `java`, `jar`, `javadoc`, `jshell`, `javap`, `jdeps`, `jlink` |
| **JVM (Java Virtual Machine)** | Virtual machine that executes JVM bytecode: loading and verifying classes, linking, managing memory, executing methods, and coordinating with the operating system. | Loading `.class` files, running bytecode via interpreter/JIT depending on implementation, garbage collection (GC) |

Three additional terms should be distinguished:

- **Java SE** is the platform and specification set comprising the language, JVM, and related standard APIs; a **JDK** is a distribution implementing the platform along with development tools.
- The **JVM** is the execution engine inside the Java runtime; it is not the Java source code compiler. `javac` is the tool that compiles Java source code.
- **Maven/Gradle and IDEs** are supporting tools outside the standard library and are not synonymous with the JDK. They help manage dependencies, builds, testing, or invoke JDK tools.

A modern JDK already includes the components needed to compile and run typical programs; there is no need to assume a separate JRE must be installed. When deploying, the application still requires a suitable runtime environment, such as a compatible JDK or runtime image.

## 2. How the components work together at runtime

A typical workflow:

~~~text
.java source code
  │  Uses Java syntax and references Java SE APIs
  ▼
javac (JDK tool)
  │  Parses syntax, checks types and APIs on classpath/module path
  ▼
.class file containing JVM bytecode
  │  java (launcher command; can load classes from directories/JARs/modules)
  ▼
JVM
  ├─ Loads, verifies, and links classes
  ├─ Executes bytecode; may JIT-compile hot sections for optimization
  ├─ Manages memory regions and garbage collection
  └─ Uses runtime library classes and interacts with the OS
  ▼
Output, I/O, system resources
~~~

**Key points to understand accurately:**

1. `.java` code is source code written in the Java language. `javac` normally translates that code into bytecode inside `.class` files. Bytecode is the instruction set of the JVM, not native machine code specific to Windows, Linux, or macOS.
2. The `java` command starts a suitable JVM runtime environment. The JVM handles loading, verifying, and executing bytecode. A JVM may interpret or use JIT compilation to optimize, depending on the implementation and runtime state; do not assume every line of code is immediately JIT-compiled.
3. The standard library participates at **both compile time and runtime**: the compiler needs to know the types and API signatures called by the code; the runtime must have compatible API implementations to execute those calls.
4. The JDK also provides other tools for packaging or analysis, but tools like `jar` and `javap` are not what execute each statement in the application.
5. The JVM is not exclusively for Java source code: other languages can have compilers that emit JVM bytecode. Therefore, "the Java language" and "the JVM" are two separate concepts.

The diagram above illustrates the ahead-of-time compile-then-run workflow. Some convenience modes can compile source code implicitly at launch, yet the distinction between source code, bytecode, and runtime remains useful.

## 3. Distinguishing them directly in a code snippet

Consider this expression:

~~~java
List<String> names = List.of("Java", "JVM");
int total = names.stream().mapToInt(String::length).sum();
~~~

- `List`, `String`, `List.of(...)`, `stream()`, `mapToInt(...)`, `length()`, and `sum()` belong to types/methods of the **standard library API** (requiring imports where appropriate, such as `java.util.List`).
- The variable declaration syntax, generic type `<String>`, assignment operator `=`, and method reference syntax `::` are how the **Java language** expresses the program.
- **`javac`** checks whether the source code is syntactically valid, well-typed, and whether the referenced methods can be found.
- The **JVM** executes the compiled instructions and invokes the implementations of the corresponding library methods.

A few easily confused pairs:

| Belongs to the language | Belongs to the standard library |
|---|---|
| Primitive types `int`, `boolean` | Wrapper classes `Integer`, `Boolean` |
| Keyword `new` | The instantiated class, e.g. `ArrayList` |
| `try`-with-resources syntax | `AutoCloseable` interface and resource classes like `Files` |
| Lambda syntax `x -> x + 1` | Functional interfaces such as `Function`, `Predicate` |
| `import` syntax | Imported package/class names such as `java.util.List` |

For example, `String` is **not a Java keyword**: it is a class in `java.lang`. Conversely, `int` is a language primitive type. The two work together but cannot be equated.

## 4. A complete compilable and runnable example

Create the file **`JavaLayersDemo.java`** with the following content (the filename must match the `public class` name):

~~~java
import java.util.List;

public class JavaLayersDemo {
    public static void main(String[] args) {
        List<String> names = List.of("Java", "JVM");
        int total = names.stream()
                .mapToInt(String::length)
                .sum();

        System.out.println("Items: " + names.size());
        System.out.println("Characters: " + total);
    }
}
~~~

Use JDK 17 or newer that supports Java 17 as a target. In the directory containing the file, run:

~~~bash
javac --release 17 JavaLayersDemo.java
java JavaLayersDemo
~~~

Expected output:

~~~text
Items: 2
Characters: 7
~~~

**Why is this output correct?** `List.of` creates a list containing two strings. `size()` returns `2`. The two strings `Java` and `JVM` have lengths `4` and `3` respectively, so `mapToInt(String::length).sum()` returns `7`. Each `System.out.println` call prints one line.

Looking layer by layer:

- **Language:** `class` declaration, `main` method, generics, variable declarations, expressions, and method reference.
- **Standard library:** `List`, `String`, Stream API, `System.out`.
- **JDK tools:** `javac` produces `JavaLayersDemo.class`; `java` launches the program.
- **JVM:** loads classes and executes bytecode along with the required library classes.

You can inspect the bytecode with a JDK tool:

~~~bash
javap -c JavaLayersDemo
~~~

The output of `javap` depends on the compiler version and bytecode representation; this is a tool for **inspecting** instructions, not a command for running the program.

If you need to distribute multiple `.class` files as an archive, `jar` packages them:

~~~bash
jar --create --file demo.jar JavaLayersDemo.class
java -cp demo.jar JavaLayersDemo
~~~

The second command still launches the JVM and produces **the same two lines of output above**; `jar` is a packaging format and does not replace the runtime.

## 5. Compatibility conditions between development and runtime

**Java's portability** comes from a shared model: code is compiled into bytecode according to the JVM specification and executed by a compatible JVM on the target operating system. However, actual runnability still depends on versions, APIs, dependencies, operating system, and resources.

| Component that must align | Practical meaning |
|---|---|
| **Target language/API version** | Code must not use syntax or APIs newer than the version the application commits to supporting. |
| **Bytecode format** | The runtime must understand the class file version produced by the compiler. Bytecode that is too new can cause `UnsupportedClassVersionError`. |
| **Libraries at runtime** | APIs and dependencies must be present in compatible versions. Successful compilation does not guarantee every class/method exists at runtime. |
| **System environment** | File paths, encoding, permissions, native libraries, and OS-dependent behavior can cause the application to behave differently. |

The `javac --release 17` command in the example tells the compiler to emit bytecode and restrict Java SE APIs to the Java 17 target. This is a better way to set a compatibility target than specifying only a source syntax level. Depending on the JDK in use, only certain `--release` values are supported; check the actual tool. This option does **not** automatically turn third-party dependencies into Java 17-compatible libraries, nor does it guarantee whole-system compatibility.

A simple verification routine:

~~~bash
java -version
javac -version
~~~

Read both outputs to confirm you are using the intended runtime and compiler. If using an IDE or Gradle/Maven, also check the JDK and compilation target configured in the project, because terminal commands and build tools may select different JDKs.

Also distinguish the **classpath/module path** from the **JVM**: these paths help the compiler and runtime locate application classes/modules and dependencies; they are not a type of virtual machine. `java.base` is a foundational module containing core APIs such as `java.lang` and `java.util`.

## 6. Pinpointing the right layer when troubleshooting

| Symptom | Most likely layer | First place to check |
|---|---|---|
| `javac` reports syntax error, type mismatch, or "cannot find symbol" | Language, compile-time visible API, or classpath/module path | Syntax, imports, types, method names, dependencies, and `--release` level |
| `UnsupportedClassVersionError` at runtime | Bytecode compatibility with the runtime JVM | JDK version used for compilation and the actual runtime |
| `ClassNotFoundException` or `NoClassDefFoundError` | Class/dependency loading at runtime | Whether the library is packaged/placed properly on the classpath/module path |
| `NoSuchMethodError` | Dependency API differs between compile time and runtime | Actual JAR/module version loaded |
| `NullPointerException` | Program logic during execution | Nullable values, data flow, and failure site in the stack trace |
| Out of memory or poor performance | Program, resources, and runtime/JVM configuration | Memory allocation, object counts, threads, GC, and measurements before optimizing |

Do not blame every runtime error on the JVM. The JVM may be executing the program faithfully while the bug stems from input data, application logic, or missing dependencies.

The garbage collector manages most object memory, but **it does not take over responsibility for closing files, sockets, or connections**. Use `try`-with-resources for resources supporting `AutoCloseable` to release them promptly.

## 7. Applying this when learning and developing Java

When reading a Java example, ask yourself in order:

1. **Which syntax belongs to the language?** For example, `new`, loops, generics, or lambdas.
2. **Which classes/methods belong to the standard library, and which are external dependencies?** For example, `List` is Java SE, while a third-party framework API requires a separate dependency.
3. **Which tool turns code into artifacts?** Identify the compiler, `--release` target, and build process.
4. **Which environment runs the artifact?** Identify the runtime/JVM, its version, and the classes/libraries placed on the execution path.
5. **At which stage did an error occur?** Compilation, class loading/linking, or execution—to choose the right line of investigation.

### Self-check

**Q1.** Is `System.out.println("Hello")` Java syntax or the standard library?  
**A:** The method-call syntax belongs to the language; `System`, `out`, and `println` are standard library API components used by that syntax.

**Q2.** Is a program compiled successfully on a new JDK guaranteed to run on an older JVM?  
**A:** No. Class file format, Java SE APIs, and dependencies must all be compatible; choose an appropriate compilation target and test on the target runtime.

**Q3.** Does installing Maven/Gradle replace installing a suitable JDK?  
**A:** No. Build tools orchestrate tasks and dependencies, yet they still require a suitable Java toolchain/compiler and runtime (which a toolchain feature may locate or provision automatically).

**Q4.** Why are `String`, `int`, and the JVM three different things?  
**A:** `String` is a standard library class, `int` is a primitive type in the language, and the JVM is the bytecode execution environment.

Keeping these four roles clear will help you choose APIs, configure builds, handle differences across environments, and read error messages according to the exact stage where they arise.