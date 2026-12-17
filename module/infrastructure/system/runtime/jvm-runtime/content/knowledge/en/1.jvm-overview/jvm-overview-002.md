# Distinguishing JDK, Runtime Environment, JVM, and Standard Library

## 1. Why Distinguish These Four Concepts?

When installing Java or deploying a Java application, you often encounter the terms **JDK**, **JRE**, **JVM**, and **Java Standard Library**. They are closely related yet handle different responsibilities. Treating them all as a single component makes it easy to pick the wrong installation package, misconfigure the environment, or misdiagnose missing-class and version errors.

Start with four questions:

- **JDK:** Which toolkit is needed to develop, compile, package, and diagnose Java applications?
- **Runtime environment:** Which components are needed for a compiled Java application to run?
- **JVM:** Which component loads and executes bytecode and manages runtime mechanisms such as stacks, heap, threads, and GC?
- **Standard library:** Where are shared classes and APIs such as `String`, collections, I/O, date/time, and networking provided?

High-level model:

```mermaid
flowchart TB
    JDK[JDK - development toolkit]
    JDK --> TOOLS[Tools: javac, jar, javadoc, jlink, jcmd...]
    JDK --> RT[Runtime environment]
    RT --> JVM[JVM - loads and executes bytecode]
    RT --> LIB[Java standard library]
    RT --> SUPPORT[Modules, resources, and supporting runtime files]
    APP[Java application and its dependencies] --> JVM
    APP --> LIB
```

This diagram illustrates functional relationships. On-disk packaging can vary between vendors and Java versions. A custom runtime image may contain only the required modules, whereas a full JDK typically includes both a runtime environment and development tools.

## 2. JVM: The Bytecode Execution Machine

**JVM (Java Virtual Machine)** is the abstract machine specified to load and execute bytecode. It defines how `.class` file structures are read, how bytecode is verified, and how runtime data areas, method invocations, exception handling, and thread coordination work.

When an application runs, the JVM handles tasks such as:

- Loading and linking class definitions when the program needs them.
- Creating and managing runtime data areas, including the heap and thread stacks.
- Executing bytecode via an interpreter or JIT-compiled machine code, depending on the implementation.
- Coordinating the garbage collector to reclaim memory of objects that are no longer reachable.
- Supporting Java threads, synchronization, and interfacing with the operating system or native code.

The JVM is not synonymous with all of Java. For example, the JVM provides the mechanism to execute a `List.add()` method call, but the `java.util.List` API definition and implementation classes like `ArrayList` belong to the Java library, not the JVM instruction set.

The JVM Specification describes the behavior that a compliant implementation must satisfy. Implementations like HotSpot and Eclipse OpenJ9 can differ in garbage collectors, JIT strategies, internal structures, options, and observability tools. Therefore, when reading operations docs or troubleshooting incidents, identify the actual JVM vendor and version.

## 3. Java Standard Library: Shared APIs

**Java Standard Library** (often called the standard library or Java class libraries) is the set of APIs and classes provided by the Java platform so applications can perform common tasks without building everything from scratch.

Some representative API groups:

| Functional group | Example API/package | Purpose |
|---|---|---|
| Core types and utilities | `java.lang`, `java.util` | `String`, `Object`, collections, collection utilities, `Optional` |
| Input/output | `java.io`, `java.nio` | File reading/writing, streams, buffers, and filesystem operations |
| Date and time | `java.time` | Dates, times, time zones, durations, and time formatting |
| Networking | `java.net`, `java.net.http` | Sockets, URIs, HTTP client, and networking capabilities |
| Concurrency | `java.util.concurrent` | Executors, futures, concurrent collections, semaphores, and locks |
| Databases | `java.sql` | JDBC API for connecting to and working with databases |
| Desktop UI | `java.awt`, `javax.swing` | Desktop UI components and graphics handling |
| Logging | `java.util.logging` | Built-in platform logging API |

Standard APIs are organized into **platform modules** in modern Java. Some commonly encountered modules include:

- `java.base`: the core foundational module providing packages such as `java.lang`, `java.util`, `java.io`, `java.time`, and many other basic APIs. This module is always included in the runtime.
- `java.logging`: standard logging API.
- `java.sql`: JDBC API.
- `java.net.http`: HTTP Client API.
- `java.desktop`: AWT and Swing APIs.

A module is a unit of packaging and dependency declaration. A module can contain multiple packages; a package is a namespace for classes. These two concepts are related but not interchangeable.

The standard library is supplied with the Java platform/runtime. Applications may still need external libraries such as Spring, Jackson, Guava, or JUnit. These libraries are application-specific dependencies; installing a JDK does not automatically supply them. Dependency management tools like Maven or Gradle typically download and include those libraries during compilation, testing, or packaging.

Do not conclude a library is part of the standard library solely from its package name or because it is written in Java. Verify whether that API belongs to the Java SE specification and its corresponding platform module.

## 4. Runtime Environment and the JRE Concept

**Runtime environment** is the set of components required to run a Java application. At a high level, it consists of:

1. A compatible JVM implementation to execute bytecode.
2. The Java libraries and modules that the application requires.
3. Other runtime files, resources, and supporting components, such as native libraries bundled with the distribution.

The term **JRE (Java Runtime Environment)** is commonly used to refer to the runtime package consisting of the JVM, Java libraries, and required supporting components. In traditional packaging, a JDK contained a JRE; users who only ran applications could install a standalone JRE package without the full development toolkit.

With modern Java, do not assume every distribution has a separate `jre` directory or always ships a standalone JRE installer. Starting with Java 9, the platform is organized into modules, and runtime images can be built or customized. Many distributions provide the runtime image inside the JDK; some vendors also offer separate runtime packages. What you need to verify is whether the runtime image contains the right JVM, version, and modules that the application requires.

Therefore, in technical documentation, "JRE" may refer to the general concept of a runtime environment, a vendor-specific runtime product, or the older packaging layout. Read the context to interpret it accurately.

### Runtime Images and Custom Runtimes

A **runtime image** is an installation layout capable of running Java applications, containing the JVM along with selected runtime modules and other necessary components. A runtime image does not necessarily include every Java SE module.

The JDK provides the `jlink` tool to create custom runtime images from the required modules. This approach is useful when deploying applications on servers or containers that require a small footprint and explicit control over runtime components.

Illustrative example on a JDK supporting the module system:

```bash
jlink --add-modules java.base,java.logging --output runtime-minimal
```

The command above creates a runtime image specifying two modules as an example. It is not a universal configuration for all applications: if an application needs `java.sql`, `java.desktop`, `java.net.http`, or other modules, those required modules must be added. You can use `jdeps` to analyze an application's module dependencies, then test the runtime image with the application itself in the target environment.

## 5. JDK: The Java Development Kit

**JDK (Java Development Kit)** is the toolkit for developers. A full JDK typically provides a runtime image along with tools to compile, package, generate documentation, analyze dependencies, and diagnose applications.

| Tool | Role |
|---|---|
| `java` | Launches Java applications and the corresponding runtime |
| `javac` | Compiles `.java` source code into bytecode in `.class` files |
| `jar` | Creates, lists, and manipulates JAR files |
| `javadoc` | Generates API documentation from source code and Javadoc comments |
| `jshell` | Interactive environment for testing Java expressions and snippets |
| `jlink` | Creates custom runtime images from modules |
| `jdeps` | Analyzes package and module dependencies of classes/JARs |
| `jcmd` | Sends diagnostic commands to a running JVM process |
| `jstack` | Captures thread dumps in environments supporting this tool |
| `jmap` | Supports inspecting the heap and generating heap dumps with appropriate options |

The exact list of tools can vary by version, vendor, and operating system. Not every command is included in a minimal runtime image. Project build tools such as Maven, Gradle, Ant, or CI systems are installed separately; they are not mandatory components of the JDK.

The JDK is also not a separate JVM. A JDK distribution includes a runtime implementation along with development tools and components required to work with the Java platform. Installing the JDK typically enables both compiling and running programs.

## 6. Relationships Between Components in the Application Lifecycle

Trace a simple program from source code to execution:

```java
package demo;

import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;

public class RuntimeParts {
    public static void main(String[] args) {
        List<String> names = new ArrayList<>();
        names.add("JDK");
        names.add("JVM");

        System.out.println(LocalDate.now());
        System.out.println(names);
    }
}
```

This example uses `java.time.LocalDate`, `java.util.List`, and `java.util.ArrayList` from the standard library. These classes are built into the `java.base` module of modern Java runtimes.

Assume the source file is located at `src/demo/RuntimeParts.java`. Compile and run with the JDK:

```bash
javac -d out src/demo/RuntimeParts.java
java -cp out demo.RuntimeParts
```

The steps can be understood as follows:

1. The developer uses the JDK, specifically `javac`, to compile the source code.
2. `javac` uses platform APIs provided by the JDK to verify class names, data types, and method signatures. It produces bytecode in `out/demo/RuntimeParts.class`.
3. When running the `java` command, the launcher selects the runtime according to configuration and starts the JVM.
4. The JVM loads the application class along with required library classes from the runtime and classpath/module path.
5. Bytecode invokes standard library APIs such as `LocalDate.now()` and `ArrayList.add()`. The JVM executes those calls; the API implementations are supplied by the runtime.

An `import` statement in source code only enables referencing short class names during compilation. It does not download libraries from the Internet, nor does it package dependencies. If an application uses an external library, that dependency must be supplied on the classpath, module path, or packaged according to the application's deployment model.

## 7. JDK Version, Runtime Version, and Compatibility

A project can be compiled with one JDK version and run on a different runtime version. To run successfully, the runtime must understand the class file version and provide the APIs that the application uses.

For example, compiling with a newer JDK and running on an overly old JVM may produce `UnsupportedClassVersionError`. If the source code uses an API introduced only in a newer Java version, compiling for or running on an older runtime may fail because that API does not exist.

In JDK 9 and later, the `--release` option helps compile source code targeting a specific Java version, covering language level, class file format, and the corresponding public API set:

```bash
javac --release 17 -d out src/demo/RuntimeParts.java
```

This example requires the active JDK to support the `--release 17` option. Choosing the right `--release` helps avoid accidentally using APIs newer than the intended runtime version. It does not automatically guarantee that all external dependencies or native code are compatible; those parts still need to be managed separately.

Beyond the Java version number, you also need to consider:

- **JVM vendor and implementation:** distributions may use HotSpot or another implementation, with different options and tools.
- **Modules present in the runtime:** a custom runtime image might lack modules required by the application.
- **Application dependencies:** third-party libraries must be the right version and present at runtime.
- **OS environment:** native libraries, permissions, environment variables, paths, and system configuration can affect the application.

## 8. Checking the Active Java Environment

When a machine has multiple JDKs or runtimes, `java` and `javac` may point to different installations due to `PATH` or `JAVA_HOME` configuration. Check rather than guess:

```bash
java -version
javac -version
```

These two commands show the versions of the executables found via the current shell environment. To view available runtime modules on Java 9 and later:

```bash
java --list-modules
java --describe-module java.base
```

To let `jdeps` analyze the module dependencies of a JAR:

```bash
jdeps --print-module-deps app.jar
```

The analysis output is useful input when building a minimal runtime. You should also verify actual execution paths, reflection, service loading, configuration, and dynamically loaded dependencies, as not all dependencies are easily inferred from static bytecode alone.

On Windows, you can use `where java` and `where javac` to inspect resolved paths. On Linux or macOS, use `which java` and `which javac`. If the two commands point to different JDK directories, adjust `PATH` and `JAVA_HOME` so build and execution workflows use the intended installation.

## 9. Common Confusions

| Confusion | Accurate understanding |
|---|---|
| JVM and JDK are the same thing | The JVM executes bytecode; the JDK is a development toolkit that includes a runtime in standard distributions |
| JRE is always a separate directory inside the JDK | That is the traditional packaging layout; modern runtime images may be organized by modules or packaged separately depending on the vendor |
| JVM contains all Java APIs | The JVM provides the execution engine; APIs like collections, I/O, and date/time belong to the standard library shipped with the runtime |
| `import` automatically downloads dependencies | `import` assists name resolution in source code; dependencies must be provided via build path, classpath, module path, or appropriate packaging |
| Installing the JDK gives you all Java ecosystem libraries | The JDK provides the standard platform and tools; third-party frameworks and libraries must be declared separately |
| Having a runtime means any application will run | The runtime must be the right version and have the modules, APIs, and dependencies the application requires |
| The smallest runtime image is always best | The runtime needs enough modules and components for actual execution paths; stripping needed modules can cause startup or feature failures |

## 10. Self-Check Exercises

1. What components does an application that already has `.class` files need to run? Distinguish the execution part from the API part.
2. Why can the JVM not replace the Java standard library?
3. Name at least four JDK tools and explain what each tool does.
4. How is JRE commonly understood? Why should you not assume every modern Java distribution has a separate `jre` directory?
5. What is the `java.base` module? Name three familiar APIs or packages provided by this module.
6. If a program uses a library like Jackson, does installing the JDK automatically provide that dependency? Why or why not?
7. An application compiles on a development machine but throws `UnsupportedClassVersionError` on the server. Which versions need to be checked?
8. When building a runtime image with `jlink`, why is it necessary to analyze modules and test the application on the resulting image?

## 11. Key Takeaways

The JDK is the toolkit for developing and operating applications; the runtime environment supplies the components required to run them; the JVM loads and executes bytecode; and the standard library provides common Java APIs called by applications. These components are distributed together in various ways. When installing or deploying, verify the exact version, runtime modules, dependencies, and tools that your project actually requires.
