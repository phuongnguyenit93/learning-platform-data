# Java SE, JDK, JVM, and the Java Ecosystem

Java is a programming language and a software execution platform. When learning or deploying Java, it is important to distinguish four concepts that are often used together: the **Java language**, **Java SE**, the **JDK**, and the **JVM**. They are closely related, yet not synonymous. Understanding the exact role of each component helps you choose the right toolset, compile for the right version, diagnose runtime issues, and build applications that can operate reliably over the long term.

This document focuses on components that are still in use in Java 27. Version information is aligned with documentation published through November 27, 2026.

## 1. Java as a Language and Platform

Java is a statically typed, object-oriented programming language that supports generic programming, concurrency, and several other programming paradigms. Java source code is typically compiled into **bytecode** stored in `.class` files. Bytecode is executed by a compatible Java virtual machine, so the same program can run across multiple operating systems and hardware architectures provided the target environment supplies an appropriate Java version.

Cross-platform portability does not mean every Java program is automatically compatible with every runtime version. An application still depends on the bytecode version, the APIs it uses, third-party libraries, runtime configuration, and any native libraries if present.

Java is also not limited to source code written in the Java language. The JVM executes the class file format and bytecode defined by the JVM specification. Consequently, languages such as Kotlin, Scala, and Groovy can compile their source code into class files to run on the JVM.

## 2. Distinguishing Java SE, JDK, and JVM

| Component | Role | Core Contents |
|---|---|---|
| Java Language | Language used to write programs | Syntax, data types, expressions, classes, interfaces, generics, exceptions, concurrency, and language rules |
| Java SE (Java Platform, Standard Edition) | Standard Java platform | Language specification, JVM specification, and standard APIs such as collections, I/O, networking, date-time, concurrency, security, and JDBC |
| JDK (Java Development Kit) | Java development and deployment toolkit | Compiler, launcher/runtime, libraries, packaging tools, documentation, and diagnostic tools |
| JVM (Java Virtual Machine) | Virtual machine that executes class files | Loading, verification, linking, initialization, and execution of bytecode; memory management and coordination with the operating system and hardware |

### 2.1. Java SE: The Standard Platform

Java SE specifies the core components that Java SE implementations must provide. This scope includes:

- **Java Language Specification (JLS):** defines the syntax and semantics of the Java language, such as type declarations, type checking, inheritance, generics, exceptions, and expressions.
- **Java Virtual Machine Specification (JVMS):** defines the representation of class files, bytecode, runtime data areas, class loading and linking processes, and the JVM instruction set.
- **Java SE API:** the standard set of APIs for applications to use common capabilities such as collections, I/O, networking, date-time processing, security, data processing, and database access via JDBC.

Java SE is a platform specification, not the name of a specific compiler or JVM. Vendors build JDK distributions based on the specification and may add their own tools or services.

### 2.2. JDK: The Development Kit

The JDK provides the environment needed to compile, run, test, package, and diagnose Java applications. A modern JDK typically includes the following groups of components:

| Tool or Component | Purpose |
|---|---|
| `javac` | Compiles Java source code into class files |
| `java` | Launches the application and JVM |
| Java SE API and standard modules | Provides standard classes, interfaces, and services for applications |
| `jar` | Creates and inspects JAR files |
| `javadoc` | Generates API documentation from source code and annotations |
| `jshell` | Experiments with Java expressions and code snippets in an interactive environment |
| `jlink` | Creates a custom runtime image from the required modules |
| `jpackage` | Packages an application into an installer package suitable for the target platform |
| `jcmd`, `jfr`, and diagnostic tools | Observes, records, and analyzes JVM activity |
| `jdeps` | Analyzes dependencies between packages and modules |

The JDK includes the runtime components required to run a program. When deploying, teams can use a full JDK or build a smaller runtime image with `jlink`, depending on operational and packaging requirements. You should not assume that production servers must have all development tools installed.

The JDK also supports the Java module system. An application can declare modules and dependencies using `module-info.java`; the `jlink` tool can use the module graph to build a runtime image containing only the necessary modules.

### 2.3. JVM: The Bytecode Execution Environment

The JVM is an abstract machine described by a specification. A JVM implementation must conform to the prescribed class file format and execution behavior, but the specification does not mandate that every vendor use the same garbage collection algorithm, memory layout, or optimization techniques.

Among widely used JDKs, **HotSpot** is a major JVM implementation. When running a program, the JVM typically performs the following tasks:

1. **Loading:** class loaders locate and load class definitions from the class path, module path, or an appropriate source.
2. **Verification and linking:** checks the structure of class files and bytecode, prepares required data, and resolves references to classes, fields, and methods.
3. **Initialization:** performs class initialization steps according to Java language rules before the class is used.
4. **Execution:** executes bytecode. HotSpot can interpret bytecode and compile frequently executed code paths into machine code via the JIT compiler to improve performance.
5. **Runtime resource management:** manages memory areas, threads, synchronization, exceptions, interfacing with native libraries, and reclaiming objects that are no longer referenced.

The JVM is not required to use an interpreter or JIT in one specific way. Those are implementation choices. Therefore, performance characteristics and runtime options can vary across JVMs even though they execute the same bytecode format.

Important runtime data areas include:

- **Heap:** a shared memory area where most objects and arrays are allocated; the garbage collector manages memory reclamation for objects that are no longer live.
- **Java Virtual Machine Stack:** each thread has its own stack to store method invocation frames, local variables, and the operand stack.
- **Program Counter (PC) Register:** each thread has a program counter register to track the position of the bytecode currently being executed.
- **Method Area and Runtime Constant Pool:** stores class structure metadata, methods, constants, and data supporting linking and reference resolution.
- **Native Method Stack and native memory:** supports native code execution and runtime components outside the Java heap.

The JVM specification defines the conceptual model and observable behavior; the detailed implementation of memory areas depends on each JVM. For example, an internal memory layout specific to HotSpot should not be treated as a mandatory requirement for all JVMs.

## 3. From Source Code to a Running Program

The typical workflow can be described as follows:

```mermaid
flowchart TD
    A[Java source code .java] --> B[javac compiler]
    B --> C[.class files and bytecode]
    C --> D[JVM loads and verifies class files]
    D --> E[Class linking and initialization]
    E --> F[Bytecode execution]
    F --> G[Interpreter and JIT on the JVM]
    G --> H[Operating system and CPU]
    I[JDK and Java SE API] --> B
    I --> D
```

Example of a minimal program:

```java
public class HelloJava {
    public static void main(String[] args) {
        System.out.println("Hello, Java 27!");
    }
}
```

With JDK 27 installed and configured in `PATH`, you can verify the version, compile, and run the program:

```bash
java --version
javac --version

javac --release 27 -d out HelloJava.java
java -cp out HelloJava
```

In this example:

- `javac` reads the source code and checks syntax, data types, and language rules.
- `--release 27` instructs the compiler to generate class files and allow only APIs belonging to Java SE 27.
- `-d out` specifies the output directory for generated class files.
- `java -cp out HelloJava` instructs the launcher to locate the `HelloJava` class in the `out` directory, start the JVM, and invoke the `main` method.

Class files have an OS-independent format, but they still carry a version. Java SE 27 supports class files with major version **71**. Older runtimes may not understand class files compiled for a newer version; additionally, the application may rely on APIs that do not exist in an older runtime. When distributing an application, clearly specify the minimum Java version it supports.

## 4. The Modern Java Ecosystem

Java SE provides the core platform. Other tools and projects complement it with development workflows, application frameworks, testing, and operations.

### 4.1. JDK Distributions

OpenJDK is the open-source development project for the JDK platform. Many vendors build and distribute JDKs based on OpenJDK source code, such as Oracle JDK, Eclipse Temurin, Amazon Corretto, Azul Zulu, Microsoft Build of OpenJDK, and BellSoft Liberica.

When choosing a distribution, consider:

- Security update policies and the vendor's support duration.
- License terms and conditions for use in production environments.
- Supported operating systems, CPU architectures, and deployment environments.
- Compatibility commitments, certifications, and enterprise support services if required by the project.
- Patch release processes and the ability to keep versions aligned across developer machines, CI, and production.

Distributions conforming to the same Java SE specification aim for platform-level compatibility. However, licensing terms, support lifetimes, bundled tools, and update release schedules may differ. Therefore, standardize on a clear JDK vendor and version for each environment of a project.

### 4.2. Development Tools and Dependency Management

- **IDEs and editors:** IntelliJ IDEA, Eclipse, and Visual Studio Code assist with writing code, navigation, refactoring, debugging, and build tool integration.
- **Build tools:** Maven and Gradle automate compilation, testing, dependency management, packaging, and CI steps. Maven Wrapper or Gradle Wrapper helps a project pin the build tool version.
- **Dependency management:** libraries are usually declared by artifact coordinates and version; verify release sources, licenses, vulnerabilities, and compatibility before upgrading.
- **Source control and CI:** Git and CI systems help track changes and run builds and tests against the target JDK.

### 4.3. APIs, Libraries, and Frameworks

Java applications typically combine Java SE APIs with libraries and frameworks suited to the problem domain:

| Category | Examples | Role |
|---|---|---|
| Web and backend | Spring Boot, Quarkus, Micronaut, Helidon | Build APIs, web services, and backend applications |
| Enterprise application standards | Jakarta EE, MicroProfile | Define APIs and deployment models for enterprise applications, distributed services, and microservices |
| Data access | JDBC, Jakarta Persistence, Hibernate | Database connectivity, querying, and relational data mapping |
| Testing | JUnit, Mockito, Testcontainers | Unit testing, component testing, and integration testing with backing services |
| System observability | JDK Flight Recorder, JDK Mission Control, JMX, OpenTelemetry, and Micrometer | Collect performance data, logs, metrics, and traces for operations and incident investigation |

The frameworks and libraries in the table belong to the ecosystem outside Java SE. They have their own release lifecycles, JDK version requirements, and compatibility policies; do not assume that installing a JDK automatically provides these frameworks.

### 4.4. Packaging and Deployment

A Java application can be packaged as a JAR, distributed alongside its dependency libraries, or packaged into a dedicated runtime image. `jlink` creates a runtime image from the required modules; `jpackage` helps create an installer package for the target platform. In cloud environments, Java applications are also commonly packaged in containers and deployed on orchestration platforms such as Kubernetes.

The choice of packaging depends on image size requirements, updateability, runtime control, deployment platform, and operational workflows. Whichever approach is chosen, record the JDK version, JVM configuration, and included dependencies so builds remain reproducible.

## 5. Key Facts About Java 27

Java 27 was officially released on **September 15, 2026**. According to the Oracle download page as of November 27, 2026, JDK 27 is the latest Java SE release and JDK 25 is the latest LTS release in Oracle's lineup. The latest published Oracle JDK 27 update is **27.0.1.1**, released on **November 17, 2026**. Oracle states an update schedule under NFTC terms for JDK 27 until March 2027; support timelines and terms from other JDK vendors may differ.

Java 27 includes nine notable JEPs. It is important to distinguish finalized features from preview or incubator features:

| JEP | Title | Status in JDK 27 | Significance |
|---|---|---|---|
| [JEP 527](https://openjdk.org/jeps/527) | Post-Quantum Hybrid Key Exchange for TLS 1.3 | Finalized | Adds post-quantum hybrid key exchange for TLS 1.3, combining a quantum-resistant algorithm with a traditional algorithm |
| [JEP 523](https://openjdk.org/jeps/523) | Make G1 the Default Garbage Collector in All Environments | Finalized | Makes G1 the default garbage collector across HotSpot environments |
| [JEP 534](https://openjdk.org/jeps/534) | Compact Object Headers by Default | Finalized | Uses compact object headers as the default layout; on 64-bit architectures, header size decreases from 96 bits to 64 bits |
| [JEP 536](https://openjdk.org/jeps/536) | JFR In-Process Data Redaction | Finalized | Redacts sensitive data in JDK Flight Recorder recordings before the data leaves the process |
| [JEP 532](https://openjdk.org/jeps/532) | Primitive Types in Patterns, `instanceof`, and `switch` | Fifth Preview | Extends pattern matching, `instanceof`, and `switch` to work with primitive types |
| [JEP 531](https://openjdk.org/jeps/531) | Lazy Constants | Third Preview | Provides an API for lazily initialized constants, keeping data immutable while giving the JVM additional optimization opportunities |
| [JEP 533](https://openjdk.org/jeps/533) | Structured Concurrency | Seventh Preview | Groups related concurrent tasks into a single unit for clearer error handling, cancellation, and lifecycle management |
| [JEP 538](https://openjdk.org/jeps/538) | PEM Encodings of Cryptographic Objects | Third Preview | Provides an API to encode and decode cryptographic keys, certificates, and certificate revocation lists in PEM format |
| [JEP 537](https://openjdk.org/jeps/537) | Vector API | Twelfth Incubator | Expresses vector computations so the JVM can map them to suitable vector instructions on supported CPUs |

The first four JEPs are finalized changes in the release. The four preview features may still change before becoming permanent features; code using preview features must be compiled and run with the corresponding `--enable-preview` option. The Vector API remains in incubator status and must be enabled according to the incubator module instructions. Do not assume preview or incubator APIs are stable for general production applications.

Beyond the JEPs, JDK 27 also includes updates to cryptography, JVM and I/O optimizations, diagnostic tools, time-zone data, and the standard library. When upgrading an environment, read the release notes for the exact distribution and update version in use, especially if the application depends on security configuration, native libraries, or specific runtime behavior.

## 6. Choosing a Java Version for a Project

Java releases feature versions on a six-month cadence. A newer release can bring new APIs and improvements, but the update window of a feature release is typically shorter than that of LTS releases. LTS labels and actual support durations must be confirmed against the JDK vendor's policy.

Selection principles:

1. **Prefer LTS when long operational life is needed:** check which LTS versions the vendor supports, the security update window, and the terms of use.
2. **Choose a feature release when there is a clear technical reason:** identify the required features, the support window, and the follow-up upgrade plan.
3. **Align the JDK across environments:** standardize the version for developer machines, CI, test environments, and production; avoid building with one JDK and running on an incompatible runtime.
4. **Declare the compatibility level when compiling:** use `javac --release` or the corresponding toolchain configuration in Maven/Gradle to control the target API and bytecode.
5. **Apply patches regularly:** monitor security advisories and vendor update schedules; do not rely solely on the major version number.
6. **Evaluate non-final features carefully:** enable preview or incubator features only when the development team accepts the risk of API changes, compatibility constraints, and upgrade costs.
7. **Measure before tuning the JVM:** collect data using JFR and diagnostic tools before changing the garbage collector, heap settings, or runtime flags.

## 7. Official References

- [Java SE 27 - JDK Downloads](https://www.oracle.com/java/technologies/downloads/) — JDK versions, updates, and LTS information in Oracle's catalog.
- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) — changes, features, APIs, compatibility issues, and release notes.
- [Consolidated JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27all-relnotes.html) — update history for JDK 27.
- [The Java Virtual Machine Specification, Java SE 27 Edition](https://docs.oracle.com/en/java/javase/27/docs/specs/jvms/index.html) — specification of class files, bytecode, runtime data areas, class loading, and execution.
- [The Java Language Specification, Java SE 27 Edition](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/index.html) — specification of the Java language.
- [The Arrival of Java 27](https://blogs.oracle.com/java/the-arrival-of-java-27) — overview of JEPs and improvements in Java 27.
- [Dev.java: Getting to know the JVM](https://dev.java/learn/jvm/) — learning resources on JDK tools, the JVM, monitoring, security, and garbage collection.
