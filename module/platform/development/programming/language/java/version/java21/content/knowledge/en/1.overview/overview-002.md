# Scope of the Language, Standard Library, JVM, and Tools in JDK 21

Java 21 is an LTS (Long-Term Support) release of the Java platform. When saying an application "uses Java 21," four related layers must be distinguished: the Java language written by developers, the standard library called by the program, the Java Virtual Machine (JVM) executing bytecode, and the JDK toolset used to develop, package, diagnose, and operate the application. These four layers work together, yet each has its own role and change cycle.

This article defines the scope of Java 21 so you can identify which layer a feature or error belongs to, which documentation to consult, and which tool to use. The content focuses on standardized features that remain relevant in application development; experimental features (preview/incubator) in a release are not treated as a stable foundation for core knowledge.

## 1. The Four Layers Making Up the Java 21 Platform

| Layer | Responsibility | Examples |
|---|---|---|
| Java Language | Syntax rules, data types, expressions, statements, and program structure | class, interface, generics, record, pattern matching |
| Java SE Standard Library | Built-in types and APIs for common tasks | `java.lang`, `java.util`, `java.io`, `java.nio`, `java.net`, `java.time`, `java.util.concurrent` |
| JVM | Loads, verifies, and executes bytecode; manages memory and coordinates with the OS | class loading, garbage collection, JIT compilation, threads |
| JDK | Distributes the development environment, including the runtime and development/operational tools | `java`, `javac`, `jar`, `javadoc`, `jshell`, `jlink`, `jpackage`, `jcmd` |

### 1.1. The Java Language

The language defines how programs are written and the meaning of source code. It includes the type system, variables, operators, control flow, classes, interfaces, inheritance, exceptions, generics, annotations, lambdas, records, and other constructs.

Java 21 continues to support the object-oriented programming model while providing more expressive modern constructs. Highlights that became final features in Java 21 include:

- **Record patterns**: allow matching and deconstructing a record's components inside conditions or `instanceof` expressions, as well as in `switch`.
- **Pattern matching for switch**: allows type patterns in `case` branches, combined with `when` guards when additional conditions are needed.
- **Virtual threads**: a concurrency platform feature used via Java APIs; they do not alter core language syntax.

Example of pattern matching in `switch`:

```java
static String describe(Object value) {
    return switch (value) {
        case null -> "no value";
        case String text -> "string with " + text.length() + " characters";
        case Integer number when number >= 0 -> "non-negative integer: " + number;
        case Integer number -> "negative integer: " + number;
        default -> "other data type";
    };
}
```

Example of a record pattern:

```java
record Point(int x, int y) {}

static int manhattanDistance(Object value) {
    if (value instanceof Point(int x, int y)) {
        return Math.abs(x) + Math.abs(y);
    }
    throw new IllegalArgumentException("Value is not a Point");
}
```

These examples illustrate the capabilities of the Java 21 language; they require no external libraries.

### 1.2. Java SE Standard Library

The standard library provides well-defined APIs so applications do not have to rebuild foundational functionality from scratch. Some commonly used package groups:

| Package Group | Typical Scope |
|---|---|
| `java.lang` | Fundamental types, `Object`, `String`, `Math`, core exceptions, and runtime classes |
| `java.util` | Collections, `Optional`, random, formatter, and utilities |
| `java.util.stream` | Pipeline data processing with the Stream API |
| `java.util.concurrent` | `Executor`, `Future`, synchronization, and concurrency utilities |
| `java.io` | Input/output streams and serialization API |
| `java.nio`, `java.nio.file` | Buffers, channels, file operations, and filesystem access |
| `java.net`, `java.net.http` | Networking and the HTTP Client |
| `java.time` | Dates, times, time zones, and durations |
| `java.sql` | JDBC database connectivity API |
| `java.security`, `javax.crypto` | Security, certificates, and cryptography |

Java 21 adds **Sequenced Collections**: a set of interfaces in the Collections Framework representing collections with a defined encounter order and providing uniform operations at both ends. The primary interfaces are `SequencedCollection`, `SequencedSet`, and `SequencedMap`. They enable writing more general code when accessing first/last elements or reversing order.

Example:

```java
import java.util.ArrayList;
import java.util.SequencedCollection;

class Main {
    public static void main(String[] args) {
        SequencedCollection<String> names = new ArrayList<>();
        names.addFirst("An");
        names.addLast("Binh");

        System.out.println(names.getFirst()); // An
        System.out.println(names.getLast());  // Binh
        System.out.println(names.reversed()); // [Binh, An]
    }
}
```

Standard library APIs can be extended across Java releases, so always consult the API documentation for the exact target version when selecting methods or packages. A third-party library, such as a web framework or a specific database driver, does not automatically become part of Java SE simply because it runs on the JDK.

### 1.3. JVM

The JVM is the execution environment for Java bytecode. The `javac` compiler translates source code into `.class` files; the JVM loads and executes that bytecode. Because bytecode and the JVM contract are specified, the same application can run on compatible JVMs across multiple operating systems and hardware architectures.

The main responsibilities of the JVM include:

- **Class loading and linking**: locating, loading, verifying, and preparing classes before use.
- **Bytecode verification**: checking the structure and safety constraints of bytecode.
- **Execution engine**: interpreting bytecode and compiling frequently executed code paths to machine code via the JIT compiler.
- **Memory management**: managing the heap, per-thread stacks, and runtime data areas.
- **Garbage collection (GC)**: reclaiming memory of unreferenced objects according to the garbage collector's rules.
- **Runtime services**: supporting threads, synchronization, exception handling, native bindings, and other runtime services.

The JVM is not synonymous with the entire JDK. The JVM is part of the Java runtime environment; the JDK also provides the compiler, packaging tools, documentation tools, and diagnostic utilities.

Java 21 includes notable runtime improvements such as finalized virtual threads and Generational ZGC. Virtual threads are managed by the Java runtime and suit applications with many concurrent tasks that primarily wait on I/O. They reduce the cost of creating and managing threads at large scale, but they do not automatically make CPU-bound operations faster, nor do they eliminate limits in databases, networks, or downstream services.

Example of creating virtual threads using the standard API:

```java
import java.util.concurrent.Executors;

class Main {
    public static void main(String[] args) throws Exception {
        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            var first = executor.submit(() -> "first task");
            var second = executor.submit(() -> "second task");

            System.out.println(first.get());
            System.out.println(second.get());
        }
    }
}
```

### 1.4. JDK

The JDK (Java Development Kit) is the toolkit for developing and working with Java applications. A JDK 21 distribution provides the Java 21 runtime along with command-line tools and development components. Vendors may distribute JDKs with different packaging, licenses, and update policies; when installing for a project, clearly identify the vendor, update version, and target operating system.

Some commonly used tools:

| Tool | Purpose |
|---|---|
| `java` | Launches an application or runs simple source code |
| `javac` | Compiles Java source code into bytecode |
| `jshell` | Interactively tests Java expressions and code snippets |
| `jar` | Creates, inspects, and manipulates JAR files |
| `javadoc` | Generates API documentation from comments and source declarations |
| `jlink` | Creates custom runtime images from modules |
| `jpackage` | Packages applications into platform-appropriate installer formats |
| `jdeps` | Analyzes package and module dependencies |
| `jcmd` | Sends diagnostic commands to a running JVM process |
| `jstack` | Captures thread dumps to analyze thread states |
| `jmap` | Inspects heap information and captures heap dumps in supported scenarios |
| `jfr` | Works with Java Flight Recorder recordings |

Not every tool is needed in every project. Developers commonly use `java` and `javac` at a basic level; tools such as `jcmd`, `jstack`, and `jfr` become valuable when investigating performance or production incidents.

## 2. Boundaries Between Java SE, JVM, and JDK

Java SE defines the platform at the language, API, and runtime behavior levels that standard Java applications can rely on. The Language Specification (JLS) describes syntax and semantics; the JVM Specification (JVMS) describes bytecode and virtual machine behavior; the API documentation describes public classes and interfaces.

The JDK is the implementation and toolset for development. A JDK includes a JVM implementation, the Java SE libraries, and tools. Therefore, when reading documentation or troubleshooting errors, identify the right layer:

- Syntax, type, or `switch` rule errors: check the language and source level version.
- Class or method not found: check the classpath/module path, API version, and dependencies.
- GC, heap, thread, or JIT issues: check JVM configuration and behavior.
- Unable to compile, package, or run diagnostics: check JDK tools and command invocations.

## 3. How Java 21 Version Affects Build and Runtime

To ensure a project actually compiles for Java 21, configure the appropriate toolchain and release level in the build system. When invoking the compiler directly, the `--release 21` option instructs `javac` to compile against the language rules, bytecode format, and public APIs of Java 21:

```bash
javac --release 21 -d out Main.java
java Main
```

Merely setting environment variables or installing JDK 21 does not guarantee that every build step uses that JDK. The build system, IDE, CI, and deployment environment must align on the toolchain version. If compiling with a newer JDK while the application must run on Java 21, `--release 21` (or the equivalent build tool setting) helps prevent accidental reliance on APIs available only in newer versions.

Three milestones should be distinguished:

1. **JDK used to run the compiler/build**: the version of the toolkit executing the build process.
2. **Compilation release level**: the target language, bytecode, and API version.
3. **Runtime used to run the application**: the actual execution environment on the target machine.

These three milestones may differ in some pipelines. What matters is that the output artifact is compatible with the supported runtime and all dependencies are compatible as well.

## 4. Determining Scope When Learning and Developing with Java 21

When encountering a new concept, place it in the right layer before applying it:

- If it is a way of writing expressions, type declarations, or control flow, determine whether it belongs to the Java language and whether it is a final feature in Java 21.
- If it is an imported class, interface, or method, identify its package and check the Java 21 API documentation, distinguishing standard APIs from external libraries.
- If it concerns how memory, threads, or bytecode are handled, examine the JVM and runtime configuration.
- If it is a command to compile, run, package, or diagnose, identify the corresponding JDK tool and verify its version.

A basic installation check:

```bash
java -version
javac -version
```

These two commands report the runtime and compiler versions resolved from the current command-line environment. If the output is not Java 21, check the executable path and project toolchain configuration before concluding that source code is incompatible.

## 5. Knowledge Scope of the Java 21 Module

In this module, "Java 21" refers to the platform for developing and running applications based on JDK 21, comprising:

- The Java language and the final features included in version 21.
- Java SE 21 standard APIs, their usage, and their compatibility boundaries.
- The JVM: bytecode, class loading, execution, memory management, GC, and runtime concurrency.
- The JDK: installation, toolchain selection, compilation, execution, packaging, documentation, and diagnostics.
- The relationship between build version, bytecode/API release level, and deployment runtime.

Frameworks, application servers, third-party libraries, DevOps workflows, and cloud services can be used alongside Java 21, but they belong to their own domains. When learning such a technology, clearly distinguish whether it is an integration around Java 21 or a component of the Java platform itself.
