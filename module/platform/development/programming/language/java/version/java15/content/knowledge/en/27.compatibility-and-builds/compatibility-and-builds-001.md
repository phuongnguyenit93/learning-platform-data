# Source Level, `--release`, and Compile-Time Available APIs (Java 15+)

## 1. The compatibility problem: what builds may not run

Suppose a development team uses **JDK 24** to compile an application, yet it must run on **Java 15**. The following two invocations look similar at first glance:

~~~bash
javac -source 15 -target 15 Release15Demo.java
javac --release 15 Release15Demo.java
~~~

They are **not equivalent**:

- `-source 15` specifies Java 15 language syntax and rules.
- `-target 15` specifies generating the **class file format** for Java 15 (major version **59**).
- **`--release 15`** specifies **Java 15 syntax, Java 15 bytecode, and the documented/supported platform API surface of Java 15**.

That is why a **major 59** class file can still call a **JDK 17** class/method and fail on a Java 15 runtime: lowering only the bytecode version is **not enough**.

**Update scope:** `--release`, Java toolchains, testing against the target runtime, and separating the API level from the source level are mechanisms that **still apply in current JDKs**, not obsolete tricks. Java 15 is the context of this lesson, **not a recommendation to use unsupported Java 15 for new production deployments**. For production, choose a runtime that remains supported by its vendor and organization, and adjust the release target accordingly.

This lesson covers theory, three compilable/runnable Java files, intentional compiler-failure cases, Maven/Gradle configuration, JAR inspection, and the boundaries of `--release` guarantees.

## 2. Distinguishing four commonly confused versions

| Concept | Question | Control |
| --- | --- | --- |
| **Build JDK** | Which version of `javac` is actually running? | `javac -version`, Maven/Gradle toolchain |
| **Source level** | Which Java syntax/language features may the source code use? | `-source` or `--source` |
| **Bytecode target** | Which JVM format is `.class` generated for? | `-target` or `--target` |
| **Platform API level** | Does the source call JDK classes/methods introduced only after the target release? | **`--release`** |

Example:

~~~text
JDK used to compile: JDK 24
Command: javac -source 15 -target 15 App.java

  Java syntax:        15
  Class file major:   59
  JDK APIs visible to compiler: may be JDK 24

Command: javac --release 15 App.java

  Java syntax:        15
  Class file major:   59
  Java SE/JDK APIs:   per supported release 15
~~~

Do not infer the `javac` version solely from `java -version`: CI/IDEs may have multiple JDKs installed, and Maven/Gradle daemons or toolchains may also use a different JDK than the terminal.

**Rule for choosing a target:** base it on the **minimum runtime version** the artifact **commits** to supporting, not simply on the newest JDK installed on the build machine.

## 3. `-source` — allowed Java language syntax

`javac -source N`/`--source N` instructs `javac` to use **the language rules of Java N**:

~~~bash
javac -source 15 Release15Demo.java
~~~

It controls acceptance of syntax such as records, switch expressions, pattern matching, and semantic rules for the corresponding release; it **does not automatically restrict the Java platform APIs present in the build JDK**.

### A new syntax example: `record`

~~~java
public record ModernSyntaxProbe(int id, String label) {
    public static void main(String[] args) {
        System.out.println(new ModernSyntaxProbe(1, "ok"));
    }
}
~~~

Records became a **final feature in Java 16**. Java 15 had records only as a **preview**, not as final syntax enabled by default under `--release 15`. Verified on JDK 24:

~~~bash
javac --release 15 ModernSyntaxProbe.java
~~~

Compilation **fails**; key diagnostic:

~~~text
error: records are not supported in -source 15
(use -source 16 or higher to enable records)
~~~

When switching to a supported release:

~~~bash
javac --release 17 ModernSyntaxProbe.java
java ModernSyntaxProbe
~~~

Stdout:

~~~text
ModernSyntaxProbe[id=1, label=ok]
~~~

**Do not equate preview features with stable Java syntax.** Preview features may change or be removed; the compiler and runtime of the preview release must typically match. Do not expect a newer JDK to re-enable every Java 15 preview feature via `--enable-preview --release 15`. In long-lived applications, use features that are already final in the minimum runtime.

## 4. `-target` — class-file major version

`-target N`/`--target N` primarily controls the **`.class` file format** emitted by the compiler.

| Java release | Class-file major |
| --- | ---: |
| Java 8 | 52 |
| Java 11 | 55 |
| Java 15 | **59** |
| Java 17 | **61** |
| Java 21 | **65** |
| Java 24 | 68 |
| Java 25 | 69 |
| Java 26 | 70 |

Inspect bytecode directly:

~~~bash
javap -verbose -classpath out15 Release15Demo
~~~

Look for the line:

~~~text
major version: 59
~~~

Class format major **59** indicates that a Java 15 JVM can in principle **read that class format**. It **does not prove** that Java 15 has all classes/methods referenced by the bytecode, all modules, dependencies, native libraries, or configuration required to run the program.

If the runtime is too old for the major version, a typical symptom is `UnsupportedClassVersionError`. If the major version matches but an API is missing, you may encounter `NoClassDefFoundError`, `NoSuchMethodError`, or other linkage errors. These two error groups have different root causes and fixes.

### Why is `-target` alone unsafe?

On a newer JDK, `-source 15 -target 15` **can compile successfully** source code that uses Java 17 APIs such as `java.util.HexFormat`, while still producing major 59 bytecode. When moved to JDK 15, the class/method may not exist.

In the example, the JDK 24 compiler warns that `system modules path` is not set for `-source 15`, so it **may produce classes that do not run on JDK 15**, and suggests using `--release 15`. This warning should not be ignored.

## 5. `--release` — source, target, and **platform APIs**

In modern JDK `javac`:

~~~bash
javac --release 15 -encoding UTF-8 -d out15 Release15Demo.java
~~~

corresponds to three layers of control:

1. **Source language rules:** syntax and language rules allowed in Java 15.
2. **Target class format:** output major version 59 for Java 15.
3. **Java SE/JDK platform API signatures:** restricts classes, constructors, and methods to Java 15 APIs.

The compiler uses symbol/API information corresponding to the target release instead of allowing source code by default to access all platform APIs of the newer build JDK. This is the officially supported `javac` mechanism for **cross-compilation**.

**Important limits/conditions:**

- `--release 15` **does not install JDK 15** and does not turn the current runtime into Java 15.
- The compiler JDK **must support** the requested release. Run `javac --help` to see which specific releases are supported: current JDKs retain only **a range** of older releases and do not guarantee every release in history.
- **JDK 15 cannot compile for Java 17** using `--release 17`; `javac` must support the target.
- Some public/exported `jdk.*` APIs supported in the target release may still be valid; `--release` is not simply "only `java.*` allowed".
- **Internal/unexported JDK APIs** are not part of a stable contract. When targeting the Java 9+ module system, `--add-exports` cannot be used to expand exports of Java SE/JDK/standard modules while `--release` is in use.
- `--release` **does not verify the actual version of all third-party JARs** or dynamic access via reflection/JNI.
- `--release` **does not itself verify** execution results on the lowest JVM version: runtime testing is a separate step.

### Do not combine `--release` with `-source`/`-target`

Invalid:

~~~bash
javac --release 15 -source 15 Release15Demo.java
javac --release 15 -target 15 Release15Demo.java
~~~

On JDK 24, the first command returns:

~~~text
error: option --source cannot be used together with --release
~~~

**Use only `--release N` for a compilation configuration.** If Maven/Gradle/IDE passes source/target at the same time, fix the configuration rather than ignoring the error.

## 6. Option matrix for JDK 24 and Java 15 target

| Command | Language | Bytecode | JDK APIs visible to compiler | Conclusion |
| --- | --- | --- | --- | --- |
| `javac App.java` | Per JDK 24 | JDK 24 default | JDK 24 | No guarantee of running on Java 15 |
| `javac -source 15 -target 15 App.java` | Java 15 | major 59 | **May include new APIs from JDK 24** | **Insufficient** to ensure API compatibility |
| `javac --release 15 App.java` | **Java 15** | **major 59** | **Java 15 platform APIs** | **Preferred when committing to run on Java 15** |
| `javac --release 17 App.java` | Java 17 | major 61 | Java 17 platform APIs | Use when min runtime is 17 |

A source file can use **ordinary class syntax** while calling an API introduced only in Java 17. Conversely, source code using `record` might call only very old APIs yet still require Java 16+ due to **language/bytecode**. Therefore, you cannot deduce "runs on older Java" from "the source looks old".

Note: if only `-source` is used without specifying a target, compiler-specific default and compatibility rules apply. To cross-compile without relying on defaults, **use `--release`**.

## 7. Complete Program A — APIs already available in Java 15

Create **`Release15Demo.java`** (UTF-8):

~~~java
import java.util.List;

public class Release15Demo {
    public static void main(String[] args) {
        String message = "Java %d; items=%d"
                .formatted(15, List.of("one", "two").size());
        System.out.println(message);
        System.out.println("check=" + message.equals("Java 15; items=2"));
    }
}
~~~

`String.formatted(...)` exists in Java 15; `List.of(...)` appeared earlier. Neither Java 17 APIs nor preview features are used.

Verified commands **on JDK 24**:

~~~bash
javac --release 15 -encoding UTF-8 -d out15 Release15Demo.java
java -cp out15 Release15Demo
~~~

Stdout:

~~~text
Java 15; items=2
check=true
~~~

Inspect class format:

~~~bash
javap -verbose -classpath out15 Release15Demo
~~~

Output line:

~~~text
major version: 59
~~~

Same source, compiled for Java 17:

~~~bash
javac --release 17 -encoding UTF-8 -d out17 Release15Demo.java
javap -verbose -classpath out17 Release15Demo
~~~

Class format is now:

~~~text
major version: 61
~~~

**Evidence:** the source stays unchanged while the newer compiler emits different bytecode according to the target release. Both `--release 15` and `--release 17` compile successfully on JDK 24.

**Verification limit:** the commands above were run on JDK 24, **not JVM 15**. If the artifact promises Java 15 runtime support, it must still be tested directly on that runtime according to your organization's capabilities and security procedures. This lesson does not recommend continuing to operate an unsupported Java 15 runtime for new systems.

## 8. Complete Program B — wrong API level when targeting Java 15

Create **`NewerApiProbe.java`**:

~~~java
import java.util.HexFormat;

public class NewerApiProbe {
    public static void main(String[] args) {
        String text = HexFormat.of().formatHex(new byte[]{0x0A, 0x2B});
        System.out.println("hex=" + text);
    }
}
~~~

`java.util.HexFormat` is a public API **since Java 17** (Javadoc states `Since: 17`). It is a valid modern API, but **does not exist in Java 15**.

### 8.1. Compiling properly for target Java 15 — must FAIL

~~~bash
javac --release 15 -encoding UTF-8 NewerApiProbe.java
~~~

JDK 24 rejects compilation; key diagnostic (machine paths omitted):

~~~text
error: cannot find symbol
import java.util.HexFormat;
                ^
symbol:   class HexFormat
location: package java.util
~~~

This is **not a compiler bug**. It is beneficial behavior: detecting code that uses APIs newer than the target release **before deployment**.

### 8.2. Using `-source/-target` on JDK 24 — may SUCCEED but is dangerous

~~~bash
javac -source 15 -target 15 -encoding UTF-8 -d outWeak NewerApiProbe.java
javap -verbose -classpath outWeak NewerApiProbe
java -cp outWeak NewerApiProbe
~~~

On JDK 24 during verification:

- Compilation **succeeds but emits a warning** that `system modules path` is not restricted to Java 15.
- `javap` reports **major version 59**.
- Running on **JDK 24** outputs:

~~~text
major version: 59
hex=0a2b
~~~

The program still depends on Java 17's `HexFormat`; **class major 59 does not make a Java 17 API exist inside a Java 15 JVM**. On Java 15, there is a risk of class loading/linkage failures such as `NoClassDefFoundError`. Do not claim that succeeding on JDK 24 proves Java 15 compatibility.

### 8.3. If the true min runtime is Java 17 — compilation succeeds

~~~bash
javac --release 17 -encoding UTF-8 -d out17 NewerApiProbe.java
java -cp out17 NewerApiProbe
~~~

Stdout:

~~~text
hex=0a2b
~~~

**Design decision:** if the library **must** support Java 15, replace `HexFormat` with a Java 15-compatible solution or separate implementations per version. If raising the minimum runtime to Java 17, that change is a **public compatibility contract**, requiring updates to documentation, build, tests, and release notes.

## 9. Complete Program C — syntax level differs from API level

File **`ModernSyntaxProbe.java`** introduced in section 3:

~~~java
public record ModernSyntaxProbe(int id, String label) {
    public static void main(String[] args) {
        System.out.println(new ModernSyntaxProbe(1, "ok"));
    }
}
~~~

Running:

~~~bash
javac --release 15 ModernSyntaxProbe.java
~~~

is rejected because records were not final in Java 15. Running:

~~~bash
javac --release 17 ModernSyntaxProbe.java
java ModernSyntaxProbe
~~~

succeeds:

~~~text
ModernSyntaxProbe[id=1, label=ok]
~~~

**Comparing B and C:**

- Example B uses very ordinary class syntax but the **wrong API release**.
- Example C needs no complex new JDK APIs, yet uses the **wrong language level**.
- `--release` properly blocks **both** kinds of incompatibility.

## 10. Build JDK, compiler toolchain, and target runtime are three distinct choices

~~~text
Dev / CI machine:
  Maven / Gradle / IDE
          │
          ▼
   Select JDK for javac (e.g., JDK 21/24)
          │
          ▼
   javac --release 15
      ├─ Java 15 syntax
      ├─ class major 59
      └─ Java 15 platform APIs
          │
          ▼
     app.jar / lib.jar
          │
          ▼
  Test on lowest committed runtime
~~~

`--release` **does not select, download, or change the JDK version used to run the compiler**. A Java toolchain is the build-tool mechanism that chooses the corresponding JDK for compile/test/javadoc; `--release` applies constraints to the compilation output.

**What to verify in practice:**

~~~bash
javac -version
java -version
javac --help
~~~

`javac --help` shows which target releases the current `javac` supports. The same project may be built with JDK 21 on CI and JDK 24 on a personal machine; without toolchain configuration, results and warnings may differ.

Record the versions of **Maven/Gradle, the compiler plugin, and the JDK actually running compilation**. Do not infer everything from `JAVA_HOME` when the Gradle daemon/IDE uses a different toolchain.

## 11. Maven: setting `maven.compiler.release`

With **Maven 3 and a Maven Compiler Plugin version supporting `release`**, a typical `pom.xml` configuration:

~~~xml
<project>
  <!-- This is an illustrative snippet; other Maven declarations are omitted. -->
  <properties>
    <maven.compiler.release>15</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>
</project>
~~~

The `maven.compiler.release` property instructs the compiler to use the release target (syntax, class file, platform APIs) rather than merely lowering the class-file format.

**Do not simultaneously set** separate `source`/`target` properties in a way that causes the plugin to pass all three options to `javac`:

~~~xml
<!-- Only illustrates what to avoid when release is already used. -->
<maven.compiler.source>15</maven.compiler.source>
<maven.compiler.target>15</maven.compiler.target>
~~~

The Maven Compiler Plugin and JDK must support the target. For new projects, replace `15` with the lowest **currently supported** runtime (for example, the version chosen by your organization) rather than treating Java 15 as a recommendation.

**Maven Toolchains** can specify a compiler JDK different from the JDK running Maven. Check actual build behavior with `mvn -version` and compiler/toolchain plugin details instead of relying on the IDE.

If a Maven project has multiple modules/executions, check that every execution for main sources uses the right target; a single module accidentally built with the default compiler can raise the minimum runtime of the entire artifact.

## 12. Gradle: combining toolchain with `options.release`

Example **Gradle Kotlin DSL `build.gradle.kts`**:

~~~kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(15)
}
~~~

Explanation:

- `languageVersion.set(JavaLanguageVersion.of(21))` selects **compiler toolchain JDK 21**, if available or if a resolver is configured.
- `options.release.set(15)` causes `JavaCompile` to enforce Java 15 syntax, class-file version, and platform APIs.
- **Toolchain 21 does not automatically run tests on JVM 15.** The test JVM and runtime matrix must be configured separately when committing to compatibility.
- This is an illustrative configuration; installation/toolchain resolver behavior depends on the Gradle version in use.

**Do not confuse with:**

~~~kotlin
java {
    sourceCompatibility = JavaVersion.VERSION_15
    targetCompatibility = JavaVersion.VERSION_15
}
~~~

These properties correspond to `-source`/`-target` and do not provide the same platform API restriction guarantees as `--release`. Current Gradle documentation also clearly distinguishes toolchains from the release flag, recommending combining them when **strict cross-compilation** is needed.

For mixed Java/Kotlin projects, `options.release` applies to **`JavaCompile`**; Kotlin's `jvmTarget` configuration is a separate concern that must be aligned and verified.

## 13. Boundaries that `--release` does not automatically check

### 13.1. Third-party libraries

`--release 15` restricts the Java platform APIs allowed by `javac` when compiling your code; it **does not downgrade external dependencies**. A third-party JAR may:

- Be compiled with major 61 (Java 17), so a Java 15 JVM cannot load it.
- Contain major 59 bytecode yet call a Java 17 class inside internal code.
- Use reflection/JNI or plugins available only on newer runtimes.

**Check dependency compatibility**, BOM/transitive dependencies, and run integration tests on the actual minimum runtime.

### 13.2. Reflection, dynamic loading, and modules

Calls such as `Class.forName("...")`, `ServiceLoader`, reflective access, JNI, or dynamic class-discovering plugins are not necessarily analyzed fully by the compiler via `--release`.

Module availability, exports/opens, `jlink` runtime images, and package lists of the target OS/JDK must still be checked. **Do not bypass API compatibility via `sun.*`, `jdk.internal.*`, or `--add-exports` for internal platform classes.**

When `--release` targets Java 9+ (including Java 15), the compiler also enforces the restriction that **`--add-exports` cannot expand exports of platform modules** belonging to the target release. This is a compatibility safeguard, not an inconvenience to work around.

### 13.3. Runtime behavior and environment

Even if classes load successfully:

- GC/JIT differ across runtimes.
- Charsets, locales, timezones, file systems, and network providers may differ.
- Native libraries and OS ABIs may be absent.
- Permissions, module config, TLS/certificates, or file paths may differ.
- Untested code paths may hit missing classes/methods later.

`--release` is not a **functional/performance certification**. Test on the real runtime and infrastructure, including failure paths.

## 14. CI/CD: verifying compatibility until the final artifact runs

A reliable pipeline:

~~~text
1. Publish minimum supported runtime.
2. Select a consistent compiler JDK/toolchain (supporting the target release).
3. Compile main sources with javac --release N.
4. Run unit tests; inspect generated sources/annotation processors.
5. Inspect class major versions and dependencies of the final artifact.
6. Run smoke/integration tests on the lowest declared runtime.
7. Test newer runtimes in the compatibility matrix as well.
8. Package and run the final JAR/container/jlink image.
9. Verify reflection, module-path, plugins, and native libraries.
10. Record build JDK/release/tests and release only when passing.
~~~

**Separating tests from the main artifact:** a project can compile main sources with `--release 15` while running test sources or the test framework on JDK 21. That may be reasonable for building, but **it does not prove the main artifact runs on Java 15**. Only real testing on the min runtime verifies those execution paths.

### Java 15 and supported versions

Java 15 **is not a supported runtime for starting new product development**. This lesson uses release 15 to illustrate the historical mechanism that led to `--release` and compatibility aspects that remain important today. If a project raises its minimum Java version to a currently supported release, update the release target, toolchains, dependency versions, and CI matrix in a controlled manner.

### Multi-release JARs are a specialized case

A **multi-release JAR** can provide class variants for multiple Java runtimes. When needed, each variant must be compiled with the appropriate release and tested across the runtime matrix. Do not use a multi-release JAR merely to mask an incompatible dependency: configuration and runtime class selection add complexity.

## 15. Common build and runtime errors

| Error/Symptom | Primary meaning | How to investigate |
| --- | --- | --- |
| `cannot find symbol HexFormat` with `--release 15` | API exists only in Java 17+ | Use a compatible API or raise min runtime deliberately |
| `records are not supported in -source 15` | Syntax finalized after Java 15 | Change syntax or release target |
| `--source cannot be used together with --release` | Conflicting compiler flags | Choose `--release` alone |
| `release version N not supported` | Compiler does not support release N | Check `javac --help` and build toolchain |
| `invalid target release` | Compiler JDK too old or wrong target | Check `javac -version`/Maven/Gradle |
| `UnsupportedClassVersionError` | JVM does not understand class-file major | Lower output release or use a newer runtime |
| `NoClassDefFoundError` | Class/API/dependency missing at runtime | Check runtime, classpath, modulepath |
| `NoSuchMethodError` | Signature mismatch between compile/runtime | Check platform/dependency versions |
| `ClassNotFoundException` | Dynamic loading could not find class | Check packaging and module/classpath |
| `InaccessibleObjectException` | Reflection blocked by module encapsulation | Use public APIs; configure modules per contract |
| CI fails while IDE passes | Different JDK/toolchain/plugin version | Pin and inspect actual running versions |
| Major 59 yet Java 15 fails | Bytecode matches, API/dependency does not | Use `--release` and min-runtime tests |

**Do not match exact error message wording verbatim across every OS/JDK**, because compiler diagnostics may vary; identify the error category and configuration decision instead.

## 16. Diagnostic tools and items to check

~~~bash
javac -version
java -version
javac --help
javap -verbose -classpath out15 Release15Demo
~~~

- `javac -version`: checks the actual compiler.
- `java -version`: checks the Java runtime executing the command.
- `javac --help`: lists the releases supported by the current compiler.
- `javap -verbose`: inspects the class-file major version.

Use `jdeps` to find certain internal JDK references when you have a JAR:

~~~bash
jdeps --jdk-internals application.jar
~~~

This is an **illustrative** command requiring a real `application.jar` file. `jdeps` does not detect all dynamic/reflection access and **does not fully certify runtime compatibility**.

### Pre-release checklist

- [ ] Defined the **supported** minimum runtime for each artifact/module.
- [ ] `--release N` matches the minimum runtime, with no conflicting `-source/-target`.
- [ ] Build JDK/toolchains are consistent across local, IDE, and CI.
- [ ] Compiler supports release N; `javac --help` verified.
- [ ] Code does not accidentally use Java platform APIs newer than the target release.
- [ ] Checked class major versions, dependency tree, and dependency min runtimes.
- [ ] Ran smoke/integration tests on the lowest declared JVM.
- [ ] Reflection, modules, native libraries, and packaging verified.
- [ ] No reliance on old preview features or out-of-contract JDK internal APIs.
- [ ] Build/runtime versions recorded and meaningful compiler warnings addressed.

## 17. Self-check questions

**Question 1.** Does `-source 15` block calling `java.util.HexFormat` on JDK 24?  
**No.** It checks syntax, not automatically newer Java platform APIs.

**Question 2.** Is `-target 15` enough to guarantee running on Java 15?  
**No.** It only controls the class-file format.

**Question 3.** What does `--release 15` check?  
**Java 15 source syntax, class-file major 59, and Java 15 supported platform APIs.**

**Question 4.** Why can major 59 bytecode still fail with `NoClassDefFoundError`?  
Because a class/method or dependency is missing on the JVM runtime, even though the class-file format is supported.

**Question 5.** Can `--release 15 -source 15` be passed together?  
**No.** `javac` rejects that option combination.

**Question 6.** Do a JDK 21 toolchain and `options.release.set(15)` automatically run tests on JDK 15?  
**No.** The toolchain selects the build JDK; the test JVM must be configured separately.

**Question 7.** If you want to use `HexFormat` while supporting Java 15, what should you do?  
Use a Java 15-compatible hex-encoding approach, split implementations per runtime, or publicly raise the **minimum runtime contract**.

**Question 8.** Why do records in Java 15 and Java 17 behave differently under `--release`?  
Because records were only a preview feature in Java 15, and became a final feature in Java 16.

**Question 9.** Why must you still test on the minimum runtime after `--release` builds PASS?  
Because runtime behavior, dependencies, reflection, JNI, module configuration, and packaging are not fully guaranteed by the compiler.

**Question 10.** Should `--release` be chosen based on the compiler JDK or the customer runtime?  
Based on the **actual minimum runtime committed to support**, with a compiler JDK capable of targeting that release.

## 18. Applicable official documentation

- Oracle Java SE 26 — **The javac Command**: `--source`, `--target`, `--release`, API restrictions, and cross-compilation. https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html
- Oracle Java SE 25 — **The javac Command**: options and flag combination rules. https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html
- Java Virtual Machine Specification — **Java SE 27 class-file major version table**: Java 15=59, 17=61, 21=65, 24=68. https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-1.html
- Oracle Java SE 17 — **`java.util.HexFormat`**, documented `Since: 17`. https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/HexFormat.html
- Oracle Java SE 15 — **`String.formatted`**. https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/lang/String.html
- Apache Maven — **Guide to Targeting a Java Version**: compiler release property. https://maven.apache.org/guides/mini/guide-java-target.html
- Maven Compiler Plugin — **Setting the --release of the Java Compiler**. https://maven.apache.org/plugins/maven-compiler-plugin-4.x/examples/set-compiler-release.html
- Gradle — **Toolchains for JVM Projects**: compiler toolchain and strict `--release`. https://docs.gradle.org/current/userguide/toolchains.html
- Gradle — **Building Java & JVM Projects**: target compatibility and API restrictions. https://docs.gradle.org/current/userguide/building_java_projects.html
- Oracle Java SE 25 — **Language updates and preview features**: preview features require matching compiler/runtime. https://docs.oracle.com/en/java/javase/25/language/java-se-language-updates.pdf
