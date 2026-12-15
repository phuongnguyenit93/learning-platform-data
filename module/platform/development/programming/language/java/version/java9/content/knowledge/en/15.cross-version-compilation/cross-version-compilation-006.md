# Combining `--release` with `module-info` and Multi-Release JARs

Java 9 introduced three capabilities often used together when publishing Java libraries: compiling for a specific Java version with `javac --release`, declaring modules with `module-info.java`, and packaging multiple implementations of the same class inside a Multi-Release JAR (MRJAR). When properly combined, a single JAR can keep its baseline API and module boundaries stable while selecting the implementation suited to the running JVM version.

The example below uses Java 9 as the baseline to illustrate features introduced in Java 9, and then adds an optimized implementation for Java 17 and later. In real projects, choose the baseline according to the runtimes the product commits to support.

## 1. Three Components Solving Three Different Problems

| Component | Role | What Needs to Be Controlled |
|---|---|---|
| `javac --release N` | Compiles source code for Java SE release N | Language syntax, bytecode version, and permitted Java SE API surface |
| `module-info.java` | Declares modules and access boundaries | Module name, `requires`, `exports`, `opens`, `uses`, `provides` |
| Multi-Release JAR | Stores alternate classes or resources per Java version | Manifest, `META-INF/versions/N` directories, and runtime entry selection rules |

### `--release` Controls Language, Bytecode, and APIs

When invoked from a newer JDK, `javac --release 9` tells the compiler to compile for Java 9: use only syntax supported by Java 9, produce Java 9-compatible bytecode, and validate API calls against Java SE 9 APIs. Similarly, `--release 17` produces output targeting Java 17.

Crucially, `--release` checks the API surface as well. Using only `-source` and `-target` on a newer JDK can still allow source code to reference APIs newer than what the target runtime has, causing failures at runtime. Therefore, prefer `--release` when releasing for a specific version.

`--release` is a compiler option. It does not run the program, does not package JARs, and does not automatically make dependent libraries compatible with the target runtime. Dependencies must also have appropriate bytecode and APIs.

### `module-info.java` Describes the Module

A named module requires a `module-info.java` descriptor. For example:

```java
module com.acme.greetings {
    exports com.acme.greetings;
}
```

`exports` allows other modules to access public types in the listed package. `requires` declares module dependencies; `opens` controls reflective access; `uses` and `provides` describe extension points via `ServiceLoader`.

For a JAR with Java 9 as its baseline, compile the descriptor alongside the baseline source set using `--release 9`. The `module-info.class` file is placed at the JAR root. When run on the module path, the JVM recognizes this JAR as a named module.

### Multi-Release JAR Selects Classes Based on the JVM

An MRJAR stores baseline classes at the standard paths and alternate classes under `META-INF/versions/<N>/`. The manifest must contain the attribute:

```text
Manifest-Version: 1.0
Multi-Release: true

```

For example, the entry `META-INF/versions/17/com/acme/greetings/Greeting.class` overrides the baseline entry `com/acme/greetings/Greeting.class` on a Java 17+ JVM. The JVM selects the directory with the highest version number that does not exceed the runtime's feature version. Older runtimes continue using the baseline class.

If `Multi-Release: true` is missing, entries inside `META-INF/versions` are not treated as MRJAR overrides.

## 2. Sample Source Set Layout

We keep the module descriptor and baseline class in the Java 9 source set, and provide an alternate implementation of the same class for Java 17:

```text
src/
  base/
    module-info.java
    com/acme/greetings/Greeting.java
  java17/
    com/acme/greetings/Greeting.java
build/
  base/
  versions/
    17/
  MANIFEST.MF
```

Contents of `src/base/module-info.java`:

```java
module com.acme.greetings {
    exports com.acme.greetings;
}
```

The baseline class `src/base/com/acme/greetings/Greeting.java` uses APIs available since Java 9:

```java
package com.acme.greetings;

import java.util.List;

public final class Greeting {
    private Greeting() {}

    public static void main(String[] args) {
        System.out.println(message());
    }

    public static String message() {
        return String.join(" ", List.of("Java", "9", "base"));
    }
}
```

The alternate implementation `src/java17/com/acme/greetings/Greeting.java` preserves the same class name and public API, while using a Java 17 text block:

```java
package com.acme.greetings;

public final class Greeting {
    private Greeting() {}

    private static final String MESSAGE = """
            Java 17+ implementation
            """.strip();

    public static void main(String[] args) {
        System.out.println(message());
    }

    public static String message() {
        return MESSAGE;
    }
}
```

Both source files produce the same binary name `com.acme.greetings.Greeting`. When running on Java 9 through Java 16, the JVM uses the baseline class. From Java 17 onward, the JVM selects the class in version directory 17. The module descriptor at the root continues to define the module name and exported packages.

## 3. Compiling Each Source Set with the Right Release

Assuming the output directories have been created, compile the module descriptor and baseline code:

```bash
javac --release 9 -d build/base src/base/module-info.java src/base/com/acme/greetings/Greeting.java
```

Compile the alternate class:

```bash
javac --release 17 -d build/versions/17 src/java17/com/acme/greetings/Greeting.java
```

Both commands use the same compiler but enforce two different compilation contracts:

- Output in `build/base` uses only Java 9 syntax and APIs, matching the JAR's baseline.
- Output in `build/versions/17` is allowed to use Java 17 syntax and APIs. JVMs older than Java 17 will not select this entry.
- `module-info.class` is produced alongside the baseline output, so it resides at the JAR root once packaged.
- The alternate class must maintain a binary name and public API compatible with the baseline class. If the alternate source set needs other shared classes, configure the compilation classpath or module path so the compiler sees those types.

Do not compile all source sets using the installed JDK's default. If running JDK 24 without `--release 17`, the alternate class could be built with Java 24 bytecode and fail to run on Java 17.

## 4. Packaging into a Multi-Release JAR

Create `build/MANIFEST.MF` with the following contents:

```text
Manifest-Version: 1.0
Multi-Release: true

```

Then package the baseline output first, followed by the version 17 output:

```bash
jar --create --file build/greetings.jar --manifest build/MANIFEST.MF -C build/base . --release 17 -C build/versions/17 .
```

In the JAR tool command, `--release 17` places the subsequent files into `META-INF/versions/17/`. This option only organizes entries during packaging; it does not compile source code and differs from `javac --release 17`.

The main entries in the JAR will look like:

```text
META-INF/MANIFEST.MF
module-info.class
com/acme/greetings/Greeting.class
META-INF/versions/17/com/acme/greetings/Greeting.class
```

Argument order matters: `-C build/base .` adds baseline files at the root; `--release 17` applies to files added after it. Placing `--release 17` before the baseline output would erroneously put baseline files into the version directory.

## 5. Verifying the Module, JAR Structure, and Runtime Behavior

Inspect the entry list:

```bash
jar --list --file build/greetings.jar
```

Inspect the module descriptor at the root:

```bash
jar --describe-module --file build/greetings.jar
```

The output should identify module `com.acme.greetings` and exported package `com.acme.greetings`.

Use the JAR tool to validate public API consistency across versions:

```bash
jar --validate --file build/greetings.jar
```

This command detects public API differences between classes across different releases within an MRJAR. It does not replace behavioral testing, integration testing, or dependency checks.

Run the module on the module path:

```bash
java --module-path build/greetings.jar --module com.acme.greetings/com.acme.greetings.Greeting
```

Expected output:

- Java 9 through Java 16: `Java 9 base`.
- Java 17 and later: `Java 17+ implementation`.

Run tests on each runtime the product commits to support. Compiling cleanly with `--release` does not prove that every dependency, module configuration, or runtime behavior is compatible.

## 6. Common Mistakes

1. **Using only `-source` and `-target`:** source code can still reference APIs newer than the target runtime. Use `--release` to lock the Java SE APIs too.
2. **Using one release for all source sets:** alternate classes cannot use newer APIs if still compiled with the baseline release; conversely, compiling the baseline with too new a release breaks compatibility on the minimum runtime.
3. **Forgetting `Multi-Release: true`:** the JVM does not treat classes inside `META-INF/versions` as alternate overrides.
4. **Wrong path or `jar` argument order:** alternate classes must sit under `META-INF/versions/N`; `jar --release N` applies only to the files that follow it.
5. **Changing the public API across versions:** callers may encounter linkage errors such as `NoSuchMethodError` depending on the runtime. Keep the public contract compatible and run `jar --validate`.
6. **Forgetting the module descriptor:** a JAR containing classes in `META-INF/versions` does not automatically become a named module. With Java 9 as the baseline, the descriptor must be compiled and placed at the JAR root.
7. **Assuming `--release` governs dependencies:** this option applies to the source set being compiled. Check the bytecode and runtime requirements of packaged libraries separately.

## 7. Design Rules When Releasing

- Choose a clear Java baseline and compile the entire baseline source set with `javac --release <base>`.
- Place `module-info.java` in the baseline source set; keep module name, exports, and module boundaries stable across implementations.
- Each alternate source set must be compiled with the release corresponding to its `META-INF/versions/N` directory.
- Keep the binary name and public API compatible between the baseline and alternate classes. If changing exported packages, service providers, or reflective access, review the module descriptor.
- Enable `Multi-Release: true`, inspect entries with `jar --list`, the descriptor with `jar --describe-module`, and APIs with `jar --validate`.
- Run tests on every supported runtime, including the module path execution flow and features present only in alternate source sets.

When these three responsibilities are cleanly separated—`--release` for the compilation contract, `module-info` for module boundaries, and MRJAR for runtime entry selection—a single artifact can serve multiple JVM versions while retaining verifiable module structure and APIs.