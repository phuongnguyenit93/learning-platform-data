# Enabling the `jdk.incubator.vector` Module When Compiling and Running

The Vector API expresses computations over multiple elements of the same type as lanes of a vector. When the CPU and JVM support it, HotSpot can compile these operations into appropriate SIMD instructions, allowing multiple elements to be processed in a single machine instruction. The API is provided through the `jdk.incubator.vector` module.

In JDK 26, the Vector API is **JEP 529 — Eleventh Incubator**. In JDK 27, the API continues in **JEP 537 — Twelfth Incubator** status. Therefore, when using it on either version, you must still explicitly add the module to the module graph and accept that the API may change or be removed in a future JDK release. This lesson uses current JDK 26/27 syntax and tooling; compile and run with your project's exact target JDK.

## 1. Confirming That Your JDK Contains the Vector API Module

`jdk.incubator.vector` is distributed with JDKs that support the Vector API; it is not a Maven/Gradle dependency to download separately. However, a minimal custom runtime image may have excluded this module.

Before configuring the project, check the compiler and runtime:

```bash
javac --version
java --version
java --describe-module jdk.incubator.vector
```

The first two commands confirm the versions of the compiler and JVM being invoked. The last command prints the module descriptor if the module exists in the JDK being used. The output should identify the module name `jdk.incubator.vector` and the exported package `jdk.incubator.vector`.

If `java --describe-module` reports that the module is not found, check `JAVA_HOME`, `PATH`, and the actual JDK used by your IDE or build tool. If the application runs on a custom runtime image built with `jlink`, that image must include this module; passing `--add-modules` at runtime cannot add a module that was stripped from the image.

## 2. Understanding What `--add-modules` Does

The Java Platform Module System resolves modules into a module graph. For application code placed on the classpath, the code belongs to the unnamed module. A JDK module is not necessarily added to the graph just because a program imports one of its packages. The `--add-modules` option specifies additional root modules to resolve.

For the Vector API, the module name to add is:

```text
jdk.incubator.vector
```

When compiling classpath code, pass the option to `javac`. When running a classpath application, pass the corresponding option to the JVM via the `java` command. Both stages have separate configurations: the compiler needs to see the module to check imports and types; the runtime needs the module in the graph to load referenced classes.

`--add-modules` does not make an incubator API stable, does not alter its JEP status, and does not enable preview features. It controls module resolution only.

## 3. Classpath Application: Compile and Run Configuration

Create a simple directory layout:

```text
vector-demo/
├── src/
│   └── Main.java
└── out/
```

Contents of `src/Main.java`:

```java
import java.util.Arrays;

import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorSpecies;

public class Main {
    private static final VectorSpecies<Float> SPECIES =
            FloatVector.SPECIES_PREFERRED;

    static float[] multiply(float[] left, float[] right) {
        if (left.length != right.length) {
            throw new IllegalArgumentException("Array lengths must match");
        }

        float[] result = new float[left.length];

        for (int i = 0; i < left.length; i += SPECIES.length()) {
            VectorMask<Float> mask = SPECIES.indexInRange(i, left.length);
            FloatVector a = FloatVector.fromArray(SPECIES, left, i, mask);
            FloatVector b = FloatVector.fromArray(SPECIES, right, i, mask);
            a.mul(b).intoArray(result, i, mask);
        }

        return result;
    }

    public static void main(String[] args) {
        float[] left = {1, 2, 3, 4, 5};
        float[] right = {10, 20, 30, 40, 50};

        System.out.println(Arrays.toString(multiply(left, right)));
    }
}
```

This example multiplies two arrays element-wise. `SPECIES_PREFERRED` chooses the vector width preferred by the runtime on the current platform. The loop increments the index by the species lane count; `indexInRange` constructs a mask so the tail iteration safely handles array lengths that are not multiples of the lane count. The mask is also passed to array load and store operations to avoid out-of-bounds access.

Compile from the `vector-demo` directory:

```bash
javac --add-modules jdk.incubator.vector -d out src/Main.java
```

Run the program:

```bash
java --add-modules jdk.incubator.vector -cp out Main
```

Output:

```text
[10.0, 40.0, 90.0, 160.0, 250.0]
```

You can package the compiled classes into a JAR:

```bash
jar --create --file vector-demo.jar --main-class Main -C out .
java --add-modules jdk.incubator.vector -jar vector-demo.jar
```

> **Key takeaway:** both the `javac` command and the `java` command include `--add-modules jdk.incubator.vector`. Configuring only one side can cause compilation to succeed while runtime fails, or vice versa.

## 4. Application Using a Named Module

If the application declares its own module via `module-info.java`, declare the dependency with `requires`. When the application module is added to the graph, the module system resolves the modules it requires.

Source layout:

```text
vector-modular-demo/
└── src/
    └── com.example.vectorapp/
        ├── module-info.java
        └── com/
            └── example/
                └── Main.java
```

Contents of `src/com.example.vectorapp/module-info.java`:

```java
module com.example.vectorapp {
    requires jdk.incubator.vector;
}
```

In `Main.java`, declare the package and import the Vector API classes as before:

```java
package com.example;

import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;

public class Main {
    private static final VectorSpecies<Float> SPECIES =
            FloatVector.SPECIES_PREFERRED;

    public static void main(String[] args) {
        FloatVector a = FloatVector.broadcast(SPECIES, 2.0f);
        FloatVector b = FloatVector.broadcast(SPECIES, 3.0f);
        System.out.println(a.mul(b));
    }
}
```

Compile the module:

```bash
javac -d out --module-source-path src --module com.example.vectorapp
```

Run the module:

```bash
java --module-path out --module com.example.vectorapp/com.example.Main
```

In this case, `requires jdk.incubator.vector` declares the dependency at the module level. When launching the application module, the module system resolves that dependency. This differs from classpath applications, where you need to add the module with `--add-modules`.

## 5. Configuration in Build Tools

For classpath projects, you must pass the option to both compilation tasks and the JVMs running the application and tests. The example below uses Gradle Kotlin DSL:

```kotlin
tasks.withType<JavaCompile>().configureEach {
    options.compilerArgs.addAll(
        listOf("--add-modules", "jdk.incubator.vector")
    )
}

tasks.withType<JavaExec>().configureEach {
    jvmArgs("--add-modules=jdk.incubator.vector")
}

tasks.withType<Test>().configureEach {
    jvmArgs("--add-modules=jdk.incubator.vector")
}
```

With Maven, configure the compiler plugin so `javac` resolves the module:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <configuration>
        <compilerArgs>
            <arg>--add-modules</arg>
            <arg>jdk.incubator.vector</arg>
        </compilerArgs>
    </configuration>
</plugin>
```

If tests run via Maven Surefire on the classpath, pass the option to the forked JVM:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <configuration>
        <argLine>--add-modules=jdk.incubator.vector</argLine>
    </configuration>
</plugin>
```

Surefire settings apply only to the test JVM. The actual application launch command, container, or service must still receive the corresponding runtime option if the program uses the classpath. If the application is a named module, prefer declaring `requires jdk.incubator.vector` in `module-info.java` and configuring the build for that module.

In an IDE, add `--add-modules jdk.incubator.vector` to the VM options of the Run/Debug Configuration for classpath applications. Also configure the compiler/build tool as shown above; Run Configuration VM options do not automatically substitute for compilation options.

## 6. Diagnosing Common Errors

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `package jdk.incubator.vector is not visible` or compiler cannot access package | Module not resolved when compiling classpath code | Add `--add-modules jdk.incubator.vector` to `javac`, or configure `requires` if using a named module |
| `Module jdk.incubator.vector not found` | JDK in use lacks the module or runtime image stripped it | Check `java --describe-module jdk.incubator.vector`, `JAVA_HOME`, `PATH`, and IDE/build tool JDK settings; rebuild custom runtime image with the module included |
| Compilation succeeds but runtime reports missing class/module | Classpath application JVM has not resolved the module | Add `--add-modules jdk.incubator.vector` to the `java` command, VM options, container command, or service launcher |
| Works on developer machine but fails in CI/production | Compiler and runtime use different JDKs, or build/test/run configurations are inconsistent | Pin the JDK toolchain/runtime to the target version; configure compile, test, and launch separately |
| Warning `using incubating module(s)` or `Using incubator modules` | JDK warns that the program uses an incubator API | This is an API status warning; read and evaluate it rather than assuming suppressing warnings solves the risk |

When you need a quick inspection of the module graph, use:

```bash
java --show-module-resolution --add-modules jdk.incubator.vector -cp out Main
```

The `--show-module-resolution` option lets you observe which modules are resolved when the JVM starts up.

## 7. Performance and Compatibility Notes

The Vector API expresses SIMD operations; it does not create additional Java threads and does not replace concurrency mechanisms. A vector operation can process multiple data lanes in a single operation, whereas concurrency typically coordinates multiple execution threads.

Do not assume that using the Vector API automatically makes a program faster. Vector instruction generation depends on CPU, architecture, vector width, the JIT compiler, and the shape of the computation. Prefer `SPECIES_PREFERRED`, handle remainder elements with a mask, benchmark on target hardware, and compare against an equivalent scalar version. The API documentation notes that a scalar fallback implementation exists if the runtime cannot compile an operation into vector instructions.

The Vector API remains incubator in JDK 26 and JDK 27. The module keeps the same name `jdk.incubator.vector`, but incubator status means signatures or API behavior can change between JDK releases. When upgrading:

1. Read the JEP and API Specification for the target JDK; do not rely on the incubator iteration count to guess whether the API is stable.
2. Install and select the exact JDK for compiler, tests, IDE, CI, and runtime.
3. Recompile code on the target JDK, address warnings or API changes, and then run tests and benchmarks on deployment hardware.
4. If packaging a minimal runtime image, confirm that `jdk.incubator.vector` is included in the image.
5. Keep Vector API usage behind an internal abstraction layer if you need the ability to swap it out when the API changes or is removed.

Because the API is not final, avoid exposing `jdk.incubator.vector.*` types in the public API of libraries that many other applications depend on. Use it only in controlled scopes where measured gains justify upgrade costs.

## 8. Practice Checklist

- [ ] `javac --version` and `java --version` point to the target JDK.
- [ ] `java --describe-module jdk.incubator.vector` confirms the module exists in the runtime.
- [ ] On the classpath, `javac` has `--add-modules jdk.incubator.vector`.
- [ ] On the classpath, the JVM launch command also has `--add-modules jdk.incubator.vector`.
- [ ] With a named module, `module-info.java` declares `requires jdk.incubator.vector`.
- [ ] Build tool, IDE, test runner, and production launch configurations are consistent.
- [ ] Incubator warnings, benchmarks, and target JDK have been verified before release.

## References

- [JEP 529 — Vector API (Eleventh Incubator)](https://openjdk.org/jeps/529) — status and goals of the Vector API in JDK 26.
- [JEP 537 — Vector API (Twelfth Incubator)](https://openjdk.org/jeps/537) — next incubator cycle in JDK 27.
- [JDK 26 API Specification: Module `jdk.incubator.vector`](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.incubator.vector/module-summary.html) — module, packages, and incubating status.
- [JDK 26 API Specification: Package `jdk.incubator.vector`](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html) — usage examples, species, masks, and performance notes.
- [JDK 26 `javac` Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html) — `--add-modules` and module configuration at compile time.
- [JDK 26 `java` Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html) — module options when running applications.
- [JDK 26 Release Notes](https://www.oracle.com/java/technologies/javase/26all-relnotes.html) and [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27all-relnotes.html) — confirming the Vector API as Eleventh and Twelfth Incubator respectively.
