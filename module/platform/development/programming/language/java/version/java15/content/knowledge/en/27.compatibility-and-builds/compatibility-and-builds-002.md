# Distinguishing Compiler and Runtime Capabilities in Java

## 1. Purpose and context

When building a Java application, "it compiles on my machine" **does not mean** "it will run on the deployment machine." Two separate questions must be answered:

1. **Can the compiler compile the source code?** What version level of Java syntax does `javac` understand, which APIs can it check, and what `.class` file version does it generate?
2. **Can the runtime execute the resulting artifact?** Which JVM does the `java` command launch, can the JVM read the `.class` format, and at runtime are all required APIs, libraries, modules, configuration, and resources present?

This lesson uses **Java 15 as an illustrative milestone** because it belongs to the Java 15 module. The principles of cross-compilation, `--release`, bytecode compatibility, toolchains, and runtime testing still apply to modern Java versions. For new production deployments, choose a vendor-supported JDK version aligned with your operational policy rather than defaulting to Java 15.

## 2. Two distinct capabilities in the same pipeline

```text
Hello.java  ── javac ──>  Hello.class  ── java/JVM ──>  running program
  source        compile     bytecode        runtime
```

| Aspect | Compiler (`javac`) | Runtime (`java` and JVM) |
|---|---|---|
| Primary input | `.java` source files, dependencies on compile classpath/module path | `.class` or JAR, dependencies on runtime classpath/module path |
| Key checks | Syntax, types, API calls visible at compile time, class-file target | Class-file version, class loading and linking, presence of APIs/dependencies, execution conditions |
| Outcome | Generates `.class` bytecode or reports compile errors | Runs the application or raises class-loading, linkage, configuration, or logic errors |
| Relevant versions | JDK actually running the compiler; `--release`; library set used at compile time | JVM actually running the app; class files and libraries to load |
| What is **not** guaranteed | Successful compilation does not prove the target machine can run it | A JVM new enough to read the bytecode does not prove all dependencies and behavior are compatible |

A single machine can have multiple JDKs. `javac -version` and `java -version` do not necessarily point to the same installation. IDEs, Maven, Gradle, and CI may use a different compiler/JVM than your terminal. Therefore, identify **the exact tools actually invoked** rather than guessing from the project name.

## 3. Three compatibility layers to verify

### 3.1. Language level (source level)

The compiler must understand the syntax used. For instance, **text blocks** are an official language feature in Java 15. If told to compile for Java 11, the compiler will reject text block syntax at compile time, even if that compiler itself is running on a newer JDK.

Syntax comprehension comes from the compiler version and language flags (such as `--release 15` or `--source 15`). An older compiler cannot be "upgraded" into a newer compiler merely by raising the target.

### 3.2. Bytecode format (class-file level)

A `.class` file carries a **major version**. The JVM must support that major version to load the class:

| Java release | Typical major version |
|---|---:|
| Java 11 | 55 |
| **Java 15** | **59** |
| Java 17 | 61 |
| Java 21 | 65 |
| Java 25 | 69 |

For example, a Java 11 JVM cannot load a Java 15 major version 59 class file and typically throws `UnsupportedClassVersionError`. Newer JVMs generally read class files from older versions, but that satisfies only the **bytecode format requirement**—it does not guarantee that all APIs and libraries will work.

To inspect a class file yourself, run `javap -verbose -classpath out Hello` and look for `major version: 59` in the example below. Check classes inside dependencies as well, not just classes compiled by your own project.

### 3.3. APIs and runtime environment

A method call may be valid against the JDK used for compilation yet not exist on the target JVM. When linking that call, the runtime can throw `NoSuchMethodError`. If a dependency class is missing, you may encounter `NoClassDefFoundError` or `ClassNotFoundException`, depending on how the class is loaded and where it fails.

Even when bytecode and APIs match, you still must check library versions, modules, JVM flags, configuration, OS/architecture, and native libraries (if any). **Class-file major version is only one piece of runnability.**

## 4. Compatible compilation: prefer `--release`

With a JDK that supports release 15, the command:

```bash
javac --release 15 -d out Hello.java
```

simultaneously enforces three Java 15 constraints:

1. **Language rules:** source code may only use language features valid for release 15.
2. **Class-file format:** generates bytecode targeting Java 15 (major 59).
3. **Platform APIs:** at compile time, only Java SE/JDK APIs published for release 15 are visible; calls to newer APIs are caught.

`--release` prevents the "old bytecode accidentally calling a new JDK API" pitfall. It is the right choice when using a newer compiler to build for a predetermined older runtime. Check which releases your installed compiler supports with `javac --help`; a compiler does not necessarily support every historical release.

**Distinguishing the three options:**

| Option | Controls | Key takeaway |
|---|---|---|
| `--source 15` | Java 15 syntax and language rules | Does not automatically restrict the APIs of the compiling JDK |
| `--target 15` | Java 15 bytecode format | Does not prevent using APIs introduced only in newer JDKs |
| `--release 15` | Source level **and** target bytecode **and** Java 15 platform APIs | Should be used when committing to run on Java 15 |

Do not combine `--release` with `--source` or `--target` in the same command. Also, `--release` does **not** automatically validate APIs of third-party libraries, runtime dependency compatibility, or all application behavior. You must still test on the actual runtime.

## 5. Runnable example: a newer compiler producing a Java 15 program

Create **`Hello.java`** with the following content:

```java
public class Hello {
    public static void main(String[] args) {
        String message = """
                Xin chào Java %s
                """.formatted("15").strip();

        System.out.println(message);
    }
}
```

This is a standalone program. Text blocks and `String.formatted(Object...)` are both in Java 15; `strip()` has been available since Java 11. The text block ends with a trailing newline; `strip()` removes leading/trailing whitespace, so the printed output is a single line.

In the directory containing `Hello.java`, using JDK 15 or a newer JDK **that supports `--release 15`**:

```bash
mkdir out
javac --release 15 -d out Hello.java
java -cp out Hello
```

Stdout of the last command:

```text
Xin chào Java 15
```

Inspect the bytecode:

```bash
javap -verbose -classpath out Hello
```

The output contains the line:

```text
major version: 59
```

If run on a **Java 15 runtime**, this class behaves as above. If run on a **Java 11 runtime**, the class cannot be loaded because major 59 is newer than what that JVM supports (55), producing `UnsupportedClassVersionError`. This failure occurs **before** the program executes `main`.

If you change the compile command to `javac --release 11 -d out Hello.java`, the example source is rejected at **compile time** for using post-Java 11 features/APIs. That is a failure of compiler target capability for the requested release, not a runtime error.

## 6. Important counterexample: old bytecode, too-new API

Create a separate file **`ApiMismatch.java`**:

```java
public class ApiMismatch {
    public static void main(String[] args) {
        System.out.println("Xin chào %s".formatted("Java"));
    }
}
```

`String.formatted(...)` appeared in Java 15. Suppose you use a **JDK 17 compiler** and run:

```bash
mkdir out
javac -source 11 -target 11 -d out ApiMismatch.java
```

The compiler may compile it successfully (possibly with a warning), because **`-source 11 -target 11` does not automatically replace JDK 17 APIs with Java 11 APIs**. The generated class has major 55, a format a Java 11 JVM can load. However, when running the class on **Java 11**, `String.formatted` does not exist in the runtime API and can raise:

```text
java.lang.NoSuchMethodError
```

The exact error message varies by version and JVM; the line above names only the **error type**, not fixed full stderr output.

The proper check when targeting Java 11:

```bash
javac --release 11 -d out ApiMismatch.java
```

This time the compiler rejects the `formatted` call right at compile time. Fix the program to use valid Java 11 APIs, or intentionally update the target runtime requirement. **Never "fix" the error by lowering `--target` alone.**

This case shows why two questions must stay separate: **Can the JVM read the class file?** and **Does the JVM have every API called by the bytecode?**

## 7. Quick matrix: do compilation and execution succeed?

The following scenarios assume the JDK/compiler supports the specified release, the source is valid, and dependencies are compatible unless noted otherwise:

| Scenario | Compile | Run on target JVM | Why? |
|---|---|---|---|
| JDK 17, `--release 15` → Java 15 | Yes | Yes, for `Hello` above | Source, bytecode, and platform APIs match Java 15 |
| JDK 17, no target set → Java 15 | Possibly yes | No for default major 61 classes | Java 15 JVM cannot read Java 17 class files |
| JDK 17, `--release 11` + text block → Java 11 | No | Never reaches runtime | Text block syntax exceeds Java 11 |
| JDK 17, `-source 11 -target 11` + `String.formatted` → Java 11 | Possibly yes | No when calling that API | Bytecode is major 55, but runtime lacks the method |
| JDK 11, `--release 15` → Java 15 | No | Never reaches runtime | Older compiler cannot support future releases |
| JDK 21, `--release 15` but dependency requires Java 17+ → Java 15 | Project code may compile | Not guaranteed | Dependency may carry class files or APIs beyond Java 15 |

"Compilation succeeded" in the last row does not certify that all dependencies will work on the target machine. In particular, the compile-time classpath and runtime classpath may contain different library versions.

## 8. Applying to Maven or Gradle builds

### Maven: declare release instead of only source/target

For a Maven project using a Maven Compiler Plugin version supporting this property, configure `pom.xml`:

```xml
<properties>
    <maven.compiler.release>15</maven.compiler.release>
</properties>
```

This property sets the compilation target. The JDK version **actually used** by Maven/Compiler Plugin must support release 15. When you need to select the exact JDK for compiling, use **Maven Toolchains** or an equivalent build configuration. `mvn -version` shows the JVM running Maven, which does not automatically prove that it is the compiler JDK when a separate toolchain is configured.

### Gradle: distinguish compiler toolchain from target release

Example **`build.gradle`** (Groovy DSL), using a Java 17 toolchain to compile while producing artifacts targeting Java 15:

```groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 15
}
```

Here:

- `toolchain.languageVersion = 17` selects the **JDK used to compile** (and generally used for toolchain-aware Java tasks).
- `options.release = 15` sets the **target language, bytecode, and platform APIs** for `JavaCompile` tasks.
- Which JVM runs Gradle and tests is **a separate check**. If Java 15 execution is required, configure test tasks or the pipeline to execute on Java 15; running tests on Java 17 does not substitute for that step.

For production releases, apply the same principle to **a currently supported runtime version** per product policy; the value 15 in both configurations only illustrates the Java 15 lesson.

## 9. Preview features and their specific limits

For language features in **preview** status in a modern JDK, both the compiler and JVM must generally enable `--enable-preview`. Preview features are tightly tied to **the exact Java release version**, unlike compatibility guarantees for stable Java code.

General example, with JDK version `N` and source code actually using a preview feature of `N`:

```bash
javac --enable-preview --release N Example.java
java --enable-preview Example
```

Here `N` is a placeholder for the **release number in use** and must be replaced with a real number when running; this is illustrative syntax, not two commands to copy verbatim. Do not use `--enable-preview` as a workaround to run newer bytecode or APIs on older JVMs. Classes carrying a preview marker require the corresponding JVM and matching flag, and cannot by default be moved to another release's JVM.

For widely distributed applications, verify clearly whether a feature is **standard or preview** on the target version. This lesson favors text blocks and `String.formatted`, which are already stable features/APIs in Java 15.

## 10. Verification workflow for building and deploying compatibility

1. **Lock down the target runtime.** Document vendor, major release, patch level, and deployment environment (server, container, or CI). Choose a supported version for new systems.
2. **Lock down the actual compiler.** Check `javac -version`, `java -version`; with Maven/Gradle, also check toolchains, IDE config, and CI. Never assume they match.
3. **Compile with `--release <target-version>`** when supported by the compiler to enforce syntax, bytecode, and platform APIs simultaneously.
4. **Inspect dependencies.** Confirm class files and minimum Java requirements for each major library; verify the runtime classpath/module path and the dependency versions actually packaged.
5. **Inspect the artifact.** Run `javap -verbose` on representative classes (and suspect dependency classes) to verify major version; check manifest, entry point, and packaging settings if using a JAR.
6. **Run tests on the target JVM.** Execute unit/integration/smoke tests on a JVM matching the deployment environment; exercise real flows hitting key APIs/dependencies. Testing only on the compiler JDK is insufficient.
7. **Verify the deployed build.** Record `java -version` directly inside the runtime environment, and verify environment variables, JVM flags, permissions, and native libraries if applicable.

Basic verification commands:

```bash
javac -version
java -version
javac --help
```

`javac --help` shows which `--release` versions the current compiler accepts. When using containers, run `java -version` **inside the actual runtime image**, not only on a developer workstation.

## 11. Identifying and handling errors by stage

| Symptom | Stage | What to check |
|---|---|---|
| Compiler does not recognize syntax or `invalid source release` | Compile | Is the compiler new enough, and what is `--release` set to? |
| `cannot find symbol` on a new API | Compile | Was the API introduced after the target release? Is `--release` set properly? |
| `UnsupportedClassVersionError` | JVM class loading | Compare class major version against target JVM; check dependencies too |
| `NoSuchMethodError`, `NoSuchFieldError` | Linking/execution | Does the API exist at runtime, or is there a library version mismatch? |
| `NoClassDefFoundError` or `ClassNotFoundException` | Class loading/lookup | Dependencies, classpath/module path, packaging, and class loaders |
| Build/tests pass in CI but deployment fails | Environment mismatch | Compare actual CI vs production JVM, runtime dependencies, flags, OS/native |

**Two common mistakes:**

- Setting `sourceCompatibility`/`targetCompatibility` or `-source`/`-target` and concluding the system is safe for an older JDK. That pair does not lock down platform APIs: `--release` and testing on the target JVM are needed.
- Seeing a newer Java run old bytecode and assuming runtime upgrades are always safe. You still must evaluate API/behavioral changes, dependencies, configuration, module access permissions, and integration testing.

## 12. Self-check understanding

**Scenario A:** A laptop uses JDK 21 to compile a Java 15 class with `--release 15`; the server has JVM 15. Is it guaranteed to run?

**Answer:** The compiler checked the language level, bytecode, and platform APIs of the compiled code. However, it is not guaranteed if dependencies, configuration, or runtime environment differ; you must test on JVM 15 and the actual deployment artifact.

**Scenario B:** `javap` reports class major 55; the server's JVM 11 also supports major 55. Why does `NoSuchMethodError` still happen?

**Answer:** The bytecode format is compatible, but the class may call an API introduced only in a newer JDK, or a dependency version differs from compile time. Compare runtime APIs and check `--release`.

**Scenario C:** Can raising `--target` to 17 on a JDK 11 compiler enable Java 17 syntax?

**Answer:** No. A JDK 11 compiler does not understand Java 17 syntax; bytecode target does not upgrade parser/compiler capabilities.

**Scenario D:** A Java 17 compiler builds with `--release 15` and tests run on Java 17. Has Java 15 execution been verified?

**Answer:** Not yet. Run tests/smoke tests on Java 15, checking both dependencies and environment. The `--release` flag does not change which JVM runs the tests.

## 13. Key takeaways

**The compiler determines whether source compiles and what bytecode/API target it emits; the runtime determines whether that artifact can actually be loaded, linked, and executed in the target environment.** Keep three levels distinct: **source syntax**, **class-file version**, and **runtime APIs/dependencies**. For cross-compilation, prefer `--release`, then verify on the real JVM of the deployment environment.

### Official documentation for reference

- [Oracle: `javac` — `--release`, `--source`, and `--target`](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html)
- [Java Virtual Machine Specification: Class File Format](https://docs.oracle.com/javase/specs/jvms/se25/html/jvms-4.html)
- [JDK 15 API: `String.formatted`](https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/lang/String.html)
- [Gradle: JVM toolchains and `options.release`](https://docs.gradle.org/current/userguide/toolchains.html)
- [Maven Compiler Plugin: configuring compiler release](https://maven.apache.org/plugins/maven-compiler-plugin-4.x/examples/set-compiler-release.html)
