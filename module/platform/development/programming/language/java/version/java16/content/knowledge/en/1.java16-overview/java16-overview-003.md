# Distinguishing Language Version, Standard Library, JVM, and JDK Tools

> **Chapter:** Java 16 Overview  
> **Scope:** Understand the four layers often lumped together as "Java version," know which document specifies each layer, and choose appropriate build and runtime settings. Examples use Java 16 for illustration while aiming for stable deployment on modern JDKs.

## Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish language/syntax version, Java SE API, bytecode/JVM format, and the JDK toolset.
2. Explain why a program can compile cleanly yet fail at runtime on an older JDK.
3. Choose appropriately among `--source`, `--target`, and `--release`.
4. Identify the actual versions of the compiler, runtime, and tools installed on a machine.
5. Configure builds, testing, and packaging to match the target JDK.

## 1. "Java 16" Can Refer to Different Layers

When someone says "this application uses Java 16," ask whether they mean the **Java 16 language**, the **Java 16 API**, **Java 16-compatible bytecode**, the **JDK 16 JVM**, or **tools from JDK 16**. These concepts are related, not synonymous.

Java SE is the platform defined by specifications and standard APIs. A JDK is a concrete development kit that provides a compiler, runtime, libraries, and tools to build and run applications for that platform. Inside a JDK is a JVM implementation, though the JVM specification does not require every vendor to use the same implementation or the same optimization algorithms.

Java 16 was a **non-LTS feature release**. Learn its stable changes to understand language evolution and source compatibility; when deploying new systems, pick a JDK still supported by a vendor under your organization's policy. A project can use a newer JDK for builds and lock its baseline with `--release 16` when Java 16 compatibility is genuinely required.

| Layer | Question to Answer | Primary Specification/Source | Java 16 Example |
| --- | --- | --- | --- |
| **Java Language** | What syntax, types, and compilation rules are permitted? | Java Language Specification (JLS), JEPs, and language change docs | `record` and pattern matching for `instanceof` became final in Java 16 |
| **Standard Library / API** | Which classes, interfaces, and methods can be called? | Java SE API Specification, Javadoc, `Since` tags | `Stream.toList()` and `Stream.mapMulti()` appeared in Java 16 |
| **Bytecode and JVM** | What is the `.class` file format and what must the runtime execute? | Java Virtual Machine Specification (JVMS) | Java 16 class files have major version 60; the JVM must support that format and bytecode |
| **JVM Implementation** | How does a specific JVM manage memory, JIT, and GC? | Vendor/JVM docs, release notes, and operational metrics | HotSpot has specific collectors and optimizations; Java 16 introduced Elastic Metaspace and ZGC improvements |
| **JDK Tools** | Which commands compile, run, inspect, and package code? | JDK Tool Specifications, tool guides, and release notes | `javac`, `java`, `jlink`, `jpackage`, `jdeps` |

Relationship diagram:

```mermaid
flowchart TD
    A["Java Source Code"] --> B["JLS: syntax and semantics"]
    B --> C["javac: compiler in the JDK"]
    C --> D[".class file: bytecode"]
    D --> E["JVMS: contract for the JVM"]
    E --> F["JVM implementation in the JDK"]
    F --> G["Running application"]
    H["Java SE API"] --> C
    H --> F
    I["JDK Tools: jdeps, jlink, jpackage..."] --> C
    I --> D
    I --> G
```

**Reading the diagram:** The JLS defines the language the compiler must accept; the API provides the types and methods source code calls; the compiler produces bytecode; the JVMS defines the bytecode execution environment; and a concrete JVM runs the program. JDK tools support each stage of this pipeline.

## 2. Language Version: What Source Code Is Allowed?

The language version defines the Java syntax and semantics accepted by the compiler. For instance, `record` became finalized in Java 16 under JEP 395, and pattern matching for `instanceof` became finalized in Java 16 under JEP 394.

Example:

```java
class ProductExample {
    record Product(String code, int quantity) {}

    static String describe(Object value) {
        if (value instanceof Product product) {
            return product.code() + ": " + product.quantity();
        }
        return "Unknown";
    }
}
```

This snippet uses two language features finalized in Java 16. If your compiler only supports Java 15 language rules, this code will not compile in Java 15 mode regardless of whether the runtime is newer or older.

### Language Is Not the Same as API

The JLS answers "what syntax may I write?" It is not a complete catalog of library methods. A program can use old syntax while calling new APIs, or use new syntax while calling only long-standing APIs.

For example:

- `record Product(...)` depends on language-level record support.
- `Stream.toList()` depends on the API having that method.
- `String.length()` has existed for a very long time; calling it does not require Java 16 syntax.

Preview features are a special case: preview syntax must be enabled according to the rules of that exact JDK release. Finalized features such as records and pattern matching for `instanceof` do not need `--enable-preview`. Do not carry preview flags from an older release into a newer JDK expecting identical behavior.

## 3. Standard Library: Which APIs May a Program Call?

The standard library consists of classes and interfaces with public contracts, such as `java.lang`, `java.util`, `java.time`, `java.nio`, and `java.util.stream`. Since Java 9, parts of the platform have been organized into modules; for example, `java.util.stream` belongs to `java.base`.

An API can be added many releases after the language or enclosing type existed. Therefore, check the **`Since` tag of the specific class or method**, rather than inferring it from the package or enclosing interface.

Java 16 examples:

| API | Java SE Milestone | Meaning |
| --- | --- | --- |
| `Stream.toList()` | `Since: 16` | Collects elements into an unmodifiable list |
| `Stream.mapMulti(...)` | `Since: 16` | Emits zero to many output elements per input element |
| `Stream.takeWhile(...)` | `Since: 9` | Older API, not a new Java 16 addition |

Example:

```java
import java.util.List;
import java.util.stream.Stream;

class ApiExample {
    static List<String> normalizedNames() {
        return Stream.of(" an ", "binh", " chi ")
                .map(String::strip)
                .map(String::toUpperCase)
                .toList();
    }
}
```

This code uses ordinary syntax, yet depends on `Stream.toList()` added in Java 16. If deployed on Java 11, the Java 11 compiler and runtime do not have that method.

### Java SE APIs vs. JDK-Specific APIs

Not every API shipped in a JDK distribution belongs to the Java SE standard:

- **Java SE API:** Standardized APIs across the Java SE platform. Prefer these when portability across compliant JDKs matters.
- **JDK-specific API:** APIs belonging to JDK-specific modules or tools. Some are documented and exported, though not all are part of the Java SE contract.
- **Internal APIs:** Not part of the public surface for applications to depend on. Accessing internal classes or members can be blocked or changed during JDK upgrades.

Do not classify an API solely by its package prefix. Check its module, API documentation, export status, and vendor support guarantees. The tool `jdeps --jdk-internals` helps identify static dependencies on internal APIs in applications and libraries.

## 4. Bytecode and JVM: How Compiled Code Is Packaged and Executed

The Java compiler generally turns source code into `.class` files containing **bytecode** and metadata. The JVM loads, verifies, links, and executes those classes. A JVM can interpret bytecode or JIT-compile hot sections to native machine code at runtime; specific optimizations depend on the JVM implementation.

### 4.1. JVMS Is the Specification; HotSpot Is One Implementation

The JVMS specifies areas such as:

- Class file structure and the constant pool.
- Data types, bytecode instruction set, and verification rules.
- Runtime data areas such as heap, thread stacks, and frames.
- Class loading, linking, and initialization mechanisms.

The JVMS **does not require every JVM to use the same garbage collection algorithm, JIT compiler, or physical memory layout**. HotSpot is the common JVM implementation across many OpenJDK and Oracle JDK distributions. Other implementations may offer different GC choices, flags, and operational behavior as long as they satisfy the specification and applicable contracts.

Consequently, a Java 16 JVM change such as Elastic Metaspace (JEP 387) or ZGC improvements (JEP 376) describes runtime/implementation behavior in that release—not new Java syntax or a Java SE method to call directly.

### 4.2. Class Files Have Their Own Version

Each `.class` file stores a `minor_version` and `major_version` pair. The JVM checks the class file version during loading. An older JVM generally cannot read class files generated for a newer version.

| Target Platform | Class File Major Version |
| --- | ---: |
| Java 8 | 52 |
| Java 11 | 55 |
| Java 16 | 60 |
| Java 17 | 61 |
| Java 21 | 65 |
| Java 25 | 69 |

For example, code compiled targeting Java 16 produces class files with major version 60. When executed on Java 15, the JVM typically throws `UnsupportedClassVersionError` because Java 15 does not support Java 16 class files.

You can inspect this with:

```bash
javap -verbose -classpath out ApiExample
```

In the output, look for `major version`. This command inspects bytecode; it does not prove that all third-party libraries or the runtime environment are compatible.

## 5. JDK: The Development Kit Containing Compiler, Runtime, and Tools

The **JDK (Java Development Kit)** is the toolkit for developing and running Java applications. A typical JDK distribution provides:

- The `javac` compiler to compile source code.
- The `java` launcher to start applications.
- A runtime, consisting of a JVM implementation and required modules/libraries.
- Development, inspection, and packaging tools such as `jar`, `javadoc`, `jshell`, `javap`, `jdeps`, `jlink`, `jpackage`, `jcmd`, and `jfr`.

An environment that only runs applications is conceptually referred to as a **runtime / JRE**: the JVM plus the libraries and components needed to execute code. How vendors package runtimes varies by product; do not assume every vendor distributes a standalone JRE installer. The JDK includes the necessary runtime components alongside development tools.

### Common Tools

| Tool | Role | Do Not Confuse With |
| --- | --- | --- |
| `javac` | Compiles `.java` into `.class` | The JVM executing the app |
| `java` | Launches the application on the runtime | The `javac` compiler |
| `jar` | Creates/inspects/updates JAR files | An application installer |
| `javadoc` | Generates API documentation from comments | The JLS specification |
| `jshell` | REPL for trying Java statements/expressions | A separate language version |
| `javap` | Inspects class files and bytecode | A build tool |
| `jdeps` | Analyzes module/package dependencies and detects some internal APIs | A runtime linker |
| `jlink` | Builds custom runtime images from modules and dependencies | A compiler or installer |
| `jpackage` | Builds platform-specific application images and installers | A Java syntax feature |
| `jcmd`, `jfr` | Process diagnostics and Java Flight Recorder analysis | Application business APIs |

`jlink` was introduced in Java 9, not Java 16. It can be used alongside `jpackage`, but it is neither a language feature nor a new Java 16 improvement. `jpackage` went through incubation earlier and became a finalized tool in Java 16 under JEP 392. When using these tools, read the documentation for the **JDK performing the build** and check which package formats the target OS supports.

### JDK, Runtime Image, and Application Packaging

- Use the **JDK** for compiling, testing, and development tasks.
- Use **`jlink`** when creating a smaller custom runtime image from required modules.
- Use **`jpackage`** when creating an application image or installer package for end users.

A custom runtime must include all modules and resources the application actually needs. Analysis via `jdeps` is a helpful step, while reflection dependencies, service providers, native libraries, and dynamic configuration still require testing. Installers also depend on the target OS and its corresponding packaging tools.

## 6. Compiler Settings: `--source`, `--target`, and `--release`

This is where the version layers are most frequently confused.

| Option | What It Controls | What It Does Not Guarantee |
| --- | --- | --- |
| `--source N` | Java syntax/language rules for version N | Does not restrict the APIs visible to the compiler |
| `--target N` | Class file version generated by the compiler | Does not restrict syntax or APIs to JDK N |
| `--release N` | Combines language rules, class file version, and supported Java/JDK APIs for version N | Does not guarantee third-party libraries or the deployment environment are compatible |

For new projects needing compatibility with a specific Java version, prefer **`--release`** instead of setting only `--source` and `--target`.

### Example: Building with JDK 21 While Targeting Java 16

Suppose the build machine has JDK 21 installed and the code uses records plus `Stream.toList()`:

```java
import java.util.List;
import java.util.stream.Stream;

public class CompatibilityDemo {
    record Item(String code, int quantity) {}

    public static void main(String[] args) {
        List<Item> items = Stream.of(
                new Item("A", 2),
                new Item("B", 0),
                new Item("C", 5)
        ).filter(item -> item.quantity() > 0).toList();

        System.out.println(items);
    }
}
```

Compile:

```bash
javac --release 16 -d out CompatibilityDemo.java
java -cp out CompatibilityDemo
javap -verbose -classpath out CompatibilityDemo
```

Results:

- The compiler applies Java 16 language rules, so `record` syntax is accepted.
- The compiler allows only APIs in the Java 16 target platform; `Stream.toList()` has existed since Java 16, so it is valid.
- The class file targets major version 60.
- It runs on Java 16 or a newer JVM supporting the class file and APIs, provided other dependencies and environment requirements are also compatible.

### Why Setting Only `--source 11 --target 11` Can Cause Failures

Suppose the compiler runs on JDK 16. If you restrict only language syntax to Java 11 and class file format to Java 11, the compiler can still see JDK 16's libraries. Code calling `Stream.toList()` can therefore compile into a class file targeting Java 11 while referencing a method that only exists starting in Java 16. When run on Java 11, the program can fail with `NoSuchMethodError`.

`--release 11` solves that exact problem by constraining the target platform's APIs as well. Code using `Stream.toList()` will fail to compile when targeting Java 11.

Do not conclude that `--release` guarantees everything: third-party libraries may require a newer JDK, reflection code may depend on runtime structure, native libraries may be incompatible, and JVM behavior can vary across vendors.

## 7. Reading Accurate Version Information on a Machine

A single machine can have multiple JDKs installed. The `java` and `javac` commands can even point to two different installation directories if `PATH` or `JAVA_HOME` is misconfigured.

Verify:

```bash
java --version
javac --version
javap -version
```

`java --version` shows which runtime launcher is invoked; `javac --version` shows which compiler is invoked. Do not infer the compiler version solely from `java --version`.

To inspect additional runtime details:

```bash
java -XshowSettings:properties -version
```

Inspect properties such as `java.version`, `java.vendor`, and `java.home`. On Windows, you can run `where.exe java` and `where.exe javac`; on Linux/macOS, run `which -a java javac` to see which executables are resolved. Then inspect `JAVA_HOME`, IDE settings, and your build system toolchains.

### Versions to Track Separately in Project Configuration

| Attribute | Example | Meaning |
| --- | --- | --- |
| Build JDK | JDK 21 | Compiler and tools invoked during the build |
| Language/API baseline | Java 16 (`--release 16`) | Target syntax and APIs the code is permitted to use |
| Class file target | Major 60 | Bytecode level generated |
| Deployment runtime | Java 16+ per support policy | Actual JVM executing the application |
| Packaging JDK tool | JDK 21 | Version of `jlink`/`jpackage` used to build packages |

These values can differ intentionally. For instance, building with JDK 21, targeting Java 16, and running on Java 21 is a valid setup if all dependencies meet the requirements. Do not confuse "JDK 21 is installed" with "the code uses Java 21 APIs."

## 8. Compatibility Checks Before Release

When upgrading a JDK or changing a target version, verify each layer:

1. **Language:** Does the code use syntax or preview features unsupported by the target?
2. **API:** Are the called classes and methods present in the minimum supported runtime? Check `Since`, deprecated, and removed APIs.
3. **Bytecode:** Do the class files use a version the target JVM can load? Verify with `javap -verbose`.
4. **JVM:** Does the application rely on GC flags, JVM options, internal APIs, or vendor-specific behavior?
5. **Tools and packaging:** Do `jlink`, `jpackage`, module paths, and package formats match the deployment OS?
6. **Dependencies:** Do third-party libraries, build plugins, agents, drivers, and native libraries support the target runtime?

Distinguish the three types of compatibility:

- **Source compatibility:** Does the source code compile under the target language rules?
- **Binary compatibility:** Does compiled bytecode/libraries link together and against the runtime?
- **Behavioral compatibility:** Does the program still behave properly with real data, time/timezones, charsets, security, GC, and environment conditions?

A successful build answers only part of the question. Run integration tests on the **minimum supported runtime** as well as the actual deployment runtime.

## 9. Which Layer Do Java 16 Changes Belong To?

The table below helps avoid calling every Java 16 change a "language feature":

| Java 16 Improvement | Primary Layer | Reference |
| --- | --- | --- |
| Records | Java Language | JEP 395, JLS |
| Pattern Matching for `instanceof` | Java Language | JEP 394, JLS |
| `Stream.toList()` and `Stream.mapMulti()` | Java SE API | Javadoc `Stream`, `Since: 16` |
| `jpackage` becomes an official tool | JDK Tool | JEP 392, JDK Tool Specifications |
| Elastic Metaspace | JVM implementation / memory management | JEP 387, release notes and runtime metrics |
| ZGC: Concurrent Thread-Stack Processing | JVM / GC implementation | JEP 376, GC documentation |
| Strong encapsulation of JDK internals by default | Platform / module / runtime policy | JEP 396; further changes in JEP 403 |

`jlink` is a JDK tool introduced in Java 9. It can be used with `jpackage`, but it is not a language feature or a new Java 16 improvement. Likewise, a GC improvement does not introduce new Java syntax, and a new Stream method does not mean the JVM changed its bytecode format.

## 10. Practice Exercises

### Exercise 1 — Classify Each Change

Classify each item into one of: **language**, **Java SE API**, **JVM**, or **JDK tool**:

- `record Product(String code) {}`
- `Stream.toList()`
- `jpackage`
- Elastic Metaspace
- Pattern matching for `instanceof`
- `jlink`

Then explain which source provides the right evidence for each item.

### Exercise 2 — Find the Cause of a Runtime Error

An application is built on JDK 16 with `--source 11 --target 11`, calls `Stream.toList()`, and produces class files with major version 55. When run on Java 11, it throws `NoSuchMethodError`.

Explain:

1. Why the syntax and bytecode appear valid for Java 11 yet the program still fails.
2. At which stage `--release 11` would catch the problem.
3. If `Stream.toList()` must be kept, what minimum Java SE runtime version is required.

### Exercise 3 — Inspect Your Environment

Run `java --version`, `javac --version`, `java -XshowSettings:properties -version`, and `javap -verbose` on a compiled class. Record:

- Runtime vendor and version.
- Compiler version.
- Runtime path (`java.home`).
- Class file major version.
- Target API version in build configuration.

Explain why these version numbers do not necessarily have to match.

### Exercise 4 — Create a Release Matrix

Pick a minimum runtime your application must support. Create a checklist covering syntax, APIs, bytecode, JVM, third-party libraries, and packaging tools. Propose a build configuration using `--release` and list the tests that must run on the minimum runtime.

## Official Documentation for Reference

- [Java Language Specification, Java SE 16](https://docs.oracle.com/javase/specs/jls/se16/html/index.html) — language syntax and semantics.
- [Java Virtual Machine Specification, Java SE 16](https://docs.oracle.com/javase/specs/jvms/se16/html/index.html) — class files, bytecode, and JVM contract.
- [Java SE 16 API Specification](https://docs.oracle.com/en/java/javase/16/docs/api/index.html) — standard APIs and `Since` tags.
- [JDK 16 Tool Specifications](https://docs.oracle.com/en/java/javase/16/docs/specs/man/) — manuals for `javac`, `java`, `jlink`, `jpackage`, `jdeps`, and other tools.
- [The `javac` Command](https://docs.oracle.com/en/java/javase/16/docs/specs/man/javac.html) — distinguishing `--source`, `--target`, and `--release`.
- [The Java SE Specifications index](https://docs.oracle.com/javase/specs/) — select the JLS/JVMS for your target Java version.
- [JEP 394 — Pattern Matching for instanceof](https://openjdk.org/jeps/394) and [JEP 395 — Records](https://openjdk.org/jeps/395) — Java 16 language changes.
- [JEP 392 — Packaging Tool](https://openjdk.org/jeps/392), [JEP 387 — Elastic Metaspace](https://openjdk.org/jeps/387), [JEP 376 — ZGC: Concurrent Thread-Stack Processing](https://openjdk.org/jeps/376) — tool and runtime changes.

**Rule of thumb:** Whenever someone says "the project uses Java 16," specify the language/API level, bytecode level, build JDK, execution JVM, and packaging toolset. Use `--release` to lock the Java SE/JDK baseline, verify the actual runtime, and test on the minimum supported version. Naming each layer clearly helps prevent "compiles fine, fails at runtime" bugs and keeps projects easy to upgrade.
