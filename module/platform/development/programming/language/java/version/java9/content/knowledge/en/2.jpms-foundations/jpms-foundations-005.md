# The Foundational Role of `java.base`

`java.base` is the foundational module of the Java Platform Module System (JPMS), introduced in Java 9. This module defines the core APIs of Java SE and sits at the root of the module graph. Java programs rely on it for fundamental types and services such as `Object`, `String`, collections, I/O, date and time processing, arithmetic, networking, security, and concurrency.

Two concepts must be distinguished: `java.base` is **the name of a module**, whereas `java.lang` is **a package exported by that module**. `java.lang` is only one part of `java.base`; it does not represent the entire module.

## 1. Position of `java.base` in the Module Graph

`java.base` is the primordial module of the Java platform:

- Every other named module has an implicit dependency on `java.base`.
- When writing `module-info.java`, you do not need to declare `requires java.base;`. The compiler automatically adds this dependency to the module descriptor.
- In the compiled descriptor, this implicit dependency is marked with the `MANDATED` modifier.
- `java.base` itself does not declare `requires` on any other module. It is the foundation upon which the remaining modules build the dependency graph.

The implicit dependency enables every named module to read the API packages exported by `java.base`. Therefore, an application module can use `String`, `List`, `Path`, or `LocalDate` without having to add `requires java.base`.

For applications running on the classpath, the source code typically has no `module-info.java` and is loaded into the unnamed module. The application still uses `java.base` APIs; omitting a module descriptor does not remove the foundational role of this module.

## 2. Core API Groups

`java.base` groups packages widely used in nearly every Java application. Some representative groups:

| Package | Role | Example APIs |
| --- | --- | --- |
| `java.lang` | Fundamental language types and mechanisms | `Object`, `String`, `Class`, `System`, `Thread`, `Throwable` |
| `java.util` | Collections and shared utilities | `List`, `Map`, `Set`, `Optional`, `Objects`, `ServiceLoader`, `Base64` |
| `java.io` | Data streams and traditional I/O | `InputStream`, `OutputStream`, `Reader`, `Writer`, `File` |
| `java.nio`, `java.nio.file` | Buffers, channels, charsets, and modern file operations | `ByteBuffer`, `Path`, `Files`, `Charset` |
| `java.time` | Date, time, and durations | `LocalDate`, `Instant`, `Duration`, `DateTimeFormatter` |
| `java.math` | Arbitrary-precision arithmetic | `BigInteger`, `BigDecimal` |
| `java.net` | Foundational networking types and operations | `URI`, `URL`, `Socket`, `InetAddress` |
| `java.util.concurrent` | Synchronization and concurrent task processing | `ExecutorService`, `CompletableFuture`, `ConcurrentHashMap` |
| `java.util.function`, `java.util.stream` | Functional types and pipeline data processing | `Function`, `Predicate`, `Stream`, `Collectors` |
| `java.security`, `javax.crypto` | Security and cryptography APIs | `MessageDigest`, `Signature`, `Cipher` |

The packages above are representative examples, not an exhaustive list. You can view the full list of exported packages in the API documentation for the `java.base` module corresponding to your JDK version.

### `java.base` Does Not Contain Every Java SE API

Several familiar APIs belong to separate modules. The implicit dependency on `java.base` does not automatically grant read access to these modules:

| Module | API Group |
| --- | --- |
| `java.sql` | JDBC and database access APIs |
| `java.xml` | XML, DOM, SAX, and JAXP |
| `java.desktop` | AWT, Swing, imaging, and printing |
| `java.logging` | Java Logging API |
| `java.net.http` | HTTP Client and WebSocket API |
| `java.compiler` | Compiler API and annotation processing |

For example, a module using JDBC must declare `requires java.sql;`. Using `java.base` does not substitute for a dependency on `java.sql`.

## 3. Relationship with `requires`, `exports`, and `opens`

JPMS manages two access directions: the current module reads other modules through dependencies, and a module provides APIs externally through exported packages.

- `requires` declares modules that the current code needs to read. Specifically, `java.base` is already implicitly required.
- `exports` exposes a package for other modules to use at compile time and runtime. `java.base` exports public API packages such as `java.lang`, `java.util`, `java.io`, and `java.time`.
- `opens` permits runtime reflective access to types and members in a package. `opens` is not the same as `exports`; exporting a package does not mean every `private` member inside can be accessed via deep reflection.

Do not depend on internal packages such as `sun.*` or `jdk.internal.*`. They are not public APIs guaranteed to be stable and can be blocked by module encapsulation. Use officially documented and exported APIs.

## 4. Example: Inspecting the Implicit Dependency

The example below creates a small named module. `module-info.java` only exports the application's package and intentionally omits `requires java.base`.

### Directory Structure

```text
src/
└── com.example.basics/
    ├── module-info.java
    └── com/example/basics/Main.java
```

### `src/com.example.basics/module-info.java`

```java
module com.example.basics {
    exports com.example.basics;
}
```

### `src/com.example.basics/com/example/basics/Main.java`

```java
package com.example.basics;

import java.lang.module.ModuleDescriptor;

public class Main {
    public static void main(String[] args) {
        Module app = Main.class.getModule();
        Module base = Object.class.getModule();

        System.out.println("java.base = " + base.getName());
        System.out.println("java.lang exported = " + base.isExported("java.lang"));
        System.out.println("app reads java.base = " + app.canRead(base));

        ModuleDescriptor descriptor = app.getDescriptor();
        descriptor.requires().stream()
                .filter(requirement -> requirement.name().equals("java.base"))
                .findFirst()
                .ifPresent(requirement -> System.out.println(
                        "java.base modifiers = " + requirement.modifiers()));
    }
}
```

### Compiling and Running

Run from the directory containing `src/` using JDK 17 or later:

```bash
javac -d out --module-source-path src -m com.example.basics
java --module-path out -m com.example.basics/com.example.basics.Main
```

Output:

```text
java.base = java.base
java.lang exported = true
app reads java.base = true
java.base modifiers = [MANDATED]
```

The output shows that the application module reads `java.base`, package `java.lang` is exported, and the compiled descriptor records the implicit dependency with the `MANDATED` modifier. The source code does not need to write `requires java.base;`.

## 5. How to Inspect Directly in the JDK

You can use the following commands to inspect the foundational module and the application's descriptor:

```bash
# List modules in the runtime image
java --list-modules

# Inspect the description and exported packages of java.base
java --describe-module java.base

# Inspect the module attribute of the compiled descriptor
javap -v out/com.example.basics/module-info.class
```

In the `javap -v` output, look for the `java.base` dependency with the `ACC_MANDATED` flag. The name shown at the class-file level is `ACC_MANDATED`; the `ModuleDescriptor` API represents the corresponding modifier as `MANDATED`.

## 6. Common Misconceptions

1. **Assuming you must explicitly declare `requires java.base`.** This dependency is already implicitly added by JPMS for every named module other than `java.base`.
2. **Assuming `java.base` contains all of Java SE.** JDBC, XML, Swing, Logging, and HTTP Client live in separate modules; applications must declare the appropriate dependencies.
3. **Equating a module with a package.** `java.base` is a module; `java.lang` and `java.util` are packages inside that module.
4. **Assuming every JDK package is a public API.** Only use officially documented and exported packages and types; avoid internal packages.
5. **Equating `exports` with `opens`.** Exporting serves public API access; opening serves runtime reflective access along package boundaries.

## 7. Notes When Designing Modules

- Treat `java.base` as the default foundation of every named module; there is no need to add an explicit dependency on it.
- Declare `requires` for each other module that the application actually uses, such as `java.sql` or `java.net.http`.
- Build public APIs only on packages that the module deliberately exports.
- When a library needs reflection, identify the exact package to open and the scope of modules receiving access; avoid widening access unnecessarily.
- Prefer public Java SE APIs rather than depending on internal JDK implementations.

## References

- [Java SE 26 API — Module `java.base`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/module-summary.html)
- [Java Language Specification — §7.7.1 Dependences](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-7.html#jls-7.7.1)
- [Java Virtual Machine Specification — Module attribute](https://docs.oracle.com/javase/specs/jvms/se26/html/jvms-4.html#jvms-4.7.25)
