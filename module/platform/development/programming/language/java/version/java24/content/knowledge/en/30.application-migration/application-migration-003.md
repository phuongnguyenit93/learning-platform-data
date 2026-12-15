# Verifying Frameworks, Libraries, Annotation Processors, and Agents Support Class-File 68

## 1. Objectives and Current Support Status

This lesson belongs to the **Upgrading Applications to Java 24** chapter of module `JAVA_VERSION_JAVA24`. The focus is verifying **all tools that read, generate, or transform Java bytecode** when an application moves to JDK 24. What must be evaluated is not only application-authored code, but also **frameworks, build tools, transitive dependencies, annotation processors, test instrumentation, Java agents, and the final runtime**.

After this lesson, you will be able to:

1. Explain that **Java 24 has class-file major version 68**, compare it with Java 17/21/23/25/27, and recognize preview-related minor versions.
2. Distinguish "the JDK can run it", "the compiler can produce class-file 68", "a library can read/modify class-file 68", and "a framework supports Java 24" — **four different commitments**.
3. Inventory the dependency graph, locate tools embedding ASM/Byte Buddy/Javassist, and verify compatibility for **Lombok, MapStruct, QueryDSL, Dagger, JaCoCo, Mockito, and APM/profiling agents**.
4. Configure **explicit annotation processing** per the change introduced in JDK 23 and prevent code generation from silently failing to run.
5. Read class-file versions via `javap -verbose`, parse file headers, and inspect multi-release/shaded/nested JARs.
6. Configure Maven/Gradle and CI to test **JDK 24**, execute tests/agents on the actual deployment JDK, and manage security and rollback.

> **Current knowledge as of 29/11/2026:** **Class-file major 68 belongs to Java 24** (JVMS §4.1); Java 25 is 69, Java 26 is 70, and Java 27 is 71. **JDK 24 is a non-LTS release past its normal update cycle**: use it to understand/evaluate the 68 milestone, while production should select a **vendor-supported JDK** and re-run the entire compatibility test suite. Library version milestones below represent the **initial versions officially announced to support Java 24**, **not advice to stay pinned on those old releases today**. Choose actively maintained patch versions, record version/digest, and test the real system; for Java 25–27, continue cross-checking class-file versions 69–71.

The Java 24 module also covers Stream Gatherers, Class-File API, virtual threads, AOT, and post-quantum cryptography. Those features may make builds/runtimes more complex, yet **they do not replace verifying class-file 68**: an outdated ASM/agent can still fail parsing the bytecode of a Java 24 class even if business logic uses no special Java 24 APIs.

## 2. What Does Class-File Version 68 Mean?

A `.class` file begins with:

```text
Byte 0..3:  CA FE BA BE      (magic)
Byte 4..5:  minor_version    (unsigned short)
Byte 6..7:  major_version    (unsigned short)
...
```

Table per the Java Virtual Machine Specification:

| Java release | Major class-file version |
|---|---:|
| Java 8 | 52 |
| Java 11 | 55 |
| Java 17 | 61 |
| Java 21 | 65 |
| Java 22 | 66 |
| Java 23 | 67 |
| **Java 24** | **68** |
| Java 25 | 69 |
| Java 26 | 70 |
| Java 27 | 71 |

**Two compatibility aspects to separate:**

- **JVM runtime**: JDK 24 reads valid class files up to its supported version (max major 68, depending on preview). A Java 21 runtime **cannot** run a major 68 file: this typically throws `UnsupportedClassVersionError`.
- **Bytecode library**: even while running on JDK 24, a framework bundling an old ASM/Byte Buddy version can still throw `IllegalArgumentException: Unsupported class file major version 68` or fail bytecode transformation. **Upgrading the JVM does not automatically upgrade ASM versions embedded inside dependencies.**

### 2.1. Minor Version and Preview

In the modern class-file format, **minor `0`** indicates a normal file, whereas **minor `65535`** can indicate a file using preview features of the corresponding Java release.

```text
Class-file major=68, minor=0
  -> Normal Java 24 class file

Class-file major=68, minor=65535
  -> Class file tied to Java 24 preview features;
     loads only when running exact Java 24 with --enable-preview enabled.
```

**Critically important:** Java 25 or 27 can load normal class-file major 68, **but cannot** run a **Java 24 preview class file 68.65535** as a normal file by turning on preview in the newer Java version. Preview bytecode is bound to the **exact release that compiled it**.

Not every program compiled with a Java 24 language feature or API receives a preview minor; `javac` marks preview only per the feature and release rules. You must **inspect the actual minor version**, not guess from source file names.

### 2.2. Separating Bytecode Target from the Build JDK

Running on JDK 24:

```bash
java --version
javac --version

# Produce Java 24 class files (major 68):
javac --release 24 -d out24 src/demo/Main.java

# Use Java 21 APIs and emit bytecode runnable on Java 21
# (only when source/dependencies are compatible):
javac --release 21 -d out21 src/demo/Main.java
```

`--release 21` simultaneously constrains **source grammar, usable standard Java APIs, and class-file target**, stricter than changing `-target` alone. **However, it does not "downgrade" third-party JAR class files**, prove all dependencies are Java 21 compatible, or adjust tool-specific generators/agents.

If the application must run on Java 21, verify **all loaded artifacts and dependencies** with an actual Java 21 runtime, not merely by seeing `javap` print major 65 on the main class.

## 3. Four Distinct Compatibility Categories to Sign Off

| Component | Question | Common failure |
|---|---|---|
| **Build tool / daemon** | Do Maven/Gradle/Groovy/Kotlin plugins run **on JDK 24**? | `Could not determine java version`, Groovy/ASM errors during Gradle startup |
| **Compiler / generator** | Do `javac` and annotation processors compile/emit the matching class version? | `NoSuchFieldError` in `com.sun.tools.javac.*`, generated types vanish |
| **Framework / library / agent** | Do proxies, instrumentation, ORM, mock engines, coverage, and agents **parse/transform major 68**? | `Unsupported class file major version 68`, `VerifyError`, transformation exception |
| **Production runtime** | Are the running JVM, modules, reflection, JNI/agents, config, and protocols all healthy? | `UnsupportedClassVersionError`, `InaccessibleObjectException`, attach/native warnings, bootstrap failures |

An application can:

- Compile Java source **successfully**, yet **Lombok/MapStruct processors never ran**, leaving generated implementations missing.
- Pass unit tests, yet **coverage reporting fails** because JaCoCo reads major 68 with an old parser.
- Run fine without monitoring, yet fail when the **APM agent** starts and instruments a new class.
- Work during direct builds, yet fail in a **Spring Boot fat JAR or shaded JAR** that packages a different ASM version than the test dependency graph.
- Work on JDK 24, yet **fail on a Java 21 runtime** due to major 68 class files or Java 24 API usage.

**Recommendation:** maintain a table listing each artifact, component version, class-file target, minimum supported JVM, target JDK readiness, and **actual test verification**. Never substitute "compiles" for "compatible".

## 4. Compatibility Milestones Confirmed by Upstream Projects

The table below reflects each project's official documentation. **Values in the "milestone" column represent only the initial release announcing Java 24 support**, not a default version to pin when building new systems in late 2026.

| Tool/library | Java 24 support milestone | Still needs verification |
|---|---|---|
| **Gradle** (running Gradle on Java 24) | **8.14+** | Gradle Wrapper and **Gradle daemon JVM**; Groovy/Kotlin/Android plugins/build logic |
| **ASM** (reading/writing class 68) | **9.7.1** adds `Opcodes.V24` | Original ASM vs. **relocated/shaded ASM** inside dependencies |
| **Byte Buddy** (runtime codegen/agents) | **1.15.4** supports Java 24; **1.17.0** extends to newer JDKs | Mockito/agents/plugins often bundle their own version; changing ASM directly may not update Byte Buddy |
| **JaCoCo** (coverage/agent) | **0.8.13** officially supports Java 24 classes | Maven/Gradle coverage plugin, runtime agent, and offline instrumentation |
| **Project Lombok** (annotation processor) | **1.18.38** added JDK 24 support | Use newer maintained releases; **1.18.48** supports up to JDK 27; test IDE/compiler |
| **Spring Boot 3.4.13** | Documentation states compatibility up to **Java 24** | Specific Boot/framework version, Spring Framework, bytecode libs, and starters |
| **Maven Compiler Plugin** | Modern 3.x releases support `release` and explicit `annotationProcessorPaths` | Actual `javac`/toolchains selected; Surefire/Failsafe and other plugins must also be compatible |

**From a JDK 27 perspective:** Gradle's compatibility matrix currently lists **9.8.0+** for running Gradle on JDK 27; Lombok **1.18.48** announces JDK 27 support. Any milestone stating "supports Java 24" **does not automatically prove Java 27 support**, even when frameworks/generators/agents work on Java 24.

### 4.1. Why Adding `asm:9.7.1` to Dependencies Is Not Enough

A framework may use:

- `org.objectweb.asm` pulled in transitively, which can be upgraded via dependency management.
- **Shaded/relocated ASM** under a private package, e.g., inside a bytecode tool or bundled compiler: adding a new ASM **does not replace** the embedded copy.
- **Byte Buddy** or another parser with its **own class-file version checks**.
- Maven/Gradle plugins using a **different classpath/plugin classloader** than runtime dependencies.
- Java agents using a separate JAR via `-javaagent` or attach, outside the application classpath.

Therefore, fixing "unsupported major 68" requires **identifying the actual component parsing/transforming bytecode**, finding the vendor's Java 24-compatible version, and **verifying the final artifact**. Blind dependency overrides can cause `NoSuchMethodError`, `LinkageError`, or plugin failures.

### 4.2. Framework Java 24 Support Does Not Guarantee the Whole Stack

For instance, Spring Boot 3.4.13 documentation notes support up to Java 24. However, a real Spring Boot service also uses:

- Hibernate/JPA proxies, CGLIB/ASM, or Byte Buddy.
- Jackson serializers/deserializers and annotation processors.
- Lombok/MapStruct/QueryDSL, validation processors, Spring AOT, or GraalVM build plugins.
- Mockito/JaCoCo/JUnit for testing, IDE tools, startup/APM agents.

**Evaluate actual versions across all components** — especially custom starters/plugins and dependencies locked by another BOM; never conclude from "Spring Boot version OK" alone.

## 5. Inventorying Source, Dependencies, and Bytecode Transformers

### 5.1. Establish an Inventory Before Changing the JDK

Record:

```text
application-version / git commit:
JDK vendor, full version/build, OS, CPU:
javac/Gradle/Maven runtime JDK:
source compatibility / --release:
generated code and processors:
framework version / BOM:
dependencies containing ASM/Byte Buddy/Javassist:
coverage / mocking / test runners:
-javaagent / attach agents / APM instrumentation:
shaded/fat/nested/multi-release JARs:
CI target Java runtime(s):
```

**Using Maven**:

```bash
mvn -version
mvn dependency:tree
mvn help:effective-pom
```

**Using the Gradle Wrapper**:

```bash
./gradlew --version
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencies --configuration testRuntimeClasspath

# Once you know which module to investigate:
./gradlew dependencyInsight --dependency byte-buddy \
    --configuration testRuntimeClasspath
./gradlew dependencyInsight --dependency asm \
    --configuration runtimeClasspath
```

Example commands use POSIX shell. On Windows PowerShell use `.\gradlew.bat`, and verify JDK paths with `Get-Command java`/`where.exe java`.

Note that **Maven dependency tree does not list all dependencies of Maven plugins and standalone agents**; Gradle's `runtimeClasspath` likewise excludes `annotationProcessor` configurations. Inspect **buildscript, plugin resolution, processor path, test runtime, javaagent artifacts, and final package** separately.

### 5.2. Categorizing Tools That Touch Class Files

| Stage | Example components | Risk at major 68 |
|---|---|---|
| Compile source | `javac`, ECJ, Kotlin/Scala/Groovy compilers | Compiler/language plugin does not yet support new syntax/JDK or target |
| Annotation processing | Lombok, MapStruct, Dagger, QueryDSL, AutoValue | Processor does not run / relies on old `javac` internals / emits invalid source or class |
| Build bytecode enhancement | ORM enhancers, shading/minification, AspectJ, Kotlin tools | Parser/rewriter does not recognize v68 |
| Tests | JUnit engine/plugin, Mockito (Byte Buddy), test classloaders | Mock/proxy/agent breaks class loading or attach |
| Coverage | JaCoCo, IDE coverage tools | Agent/instrumenter rejects major 68 |
| Runtime framework | Dependency injection, proxies, AOP, serializers | Parse/enhance failure when the first class loads |
| Agents | `-javaagent`, profilers, OpenTelemetry/APM, JVMTI | Transformer fails to understand 68, startup errors or lazy path failures |
| Packaging | Spring Boot repackager, shade/assembly, multi-release JAR tools | Final artifact differs from test classpath |

**Do not treat `jdeps` as full compatibility certification**. It helps analyze static bytecode dependencies, but does not observe all reflection, runtime proxies, generated classes, or shaded libraries.

## 6. Inspecting Built Artifact Class-File Versions

### 6.1. `javap -verbose`: Inspecting Exact Major and Minor Versions

Create **`App24.java`**:

```java
public class App24 {
    public static void main(String[] args) {
        System.out.println("Hello, Java 24 class file");
    }
}
```

Compile with JDK 24 and inspect:

```bash
java --version
javac --version
javac --release 24 App24.java
javap -verbose App24
java App24
```

In the `javap` output, look for:

```text
minor version: 0
major version: 68
```

With Windows PowerShell:

```powershell
javap -verbose App24 | Select-String 'minor version|major version'
```

Compare when building Java 21-compatible source:

```bash
javac --release 21 -d out21 App24.java
javap -verbose -classpath out21 App24
```

Here major is **65**. `--release 21` checks both Java language level and Java 21 standard APIs, **but does not downgrade third-party JAR versions**. If the application must run on Java 21, launch an actual JDK 21 in integration tests and verify every dependency.

### 6.2. Reading `.class` Headers with Standard Java Without ASM

Create file **`ClassFile68Audit.java`**:

```java
import java.io.DataInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Enumeration;
import java.util.jar.JarEntry;
import java.util.jar.JarFile;

public class ClassFile68Audit {
    record Version(int major, int minor) {}

    static Version version(InputStream input) throws IOException {
        DataInputStream data = new DataInputStream(input);
        if (data.readInt() != 0xCAFEBABE) {
            throw new IOException("Not a Java .class file");
        }
        int minor = data.readUnsignedShort();
        int major = data.readUnsignedShort();
        return new Version(major, minor);
    }

    static void show(String name, Version v, boolean multiReleaseEntry) {
        System.out.printf("%s: major=%d minor=%d",
                name, v.major(), v.minor());
        if (v.major() == 68) System.out.print(" [Java 24]");
        if (v.major() > 68) System.out.print(" [newer than Java 24]");
        if (v.minor() == 65535) System.out.print(" [PREVIEW]");
        if (multiReleaseEntry) {
            System.out.print(" [MULTI-RELEASE ENTRY]");
        }
        System.out.println();
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: java ClassFile68Audit <file.class|file.jar>");
        }
        Path path = Path.of(args[0]);

        if (!path.toString().endsWith(".jar")) {
            try (InputStream in = Files.newInputStream(path)) {
                show(path.toString(), version(in), false);
            }
            return;
        }

        try (JarFile jar = new JarFile(path.toFile())) {
            Enumeration<JarEntry> entries = jar.entries();
            int count = 0;
            while (entries.hasMoreElements()) {
                JarEntry entry = entries.nextElement();
                if (entry.isDirectory()
                        || !entry.getName().endsWith(".class")) {
                    continue;
                }
                try (InputStream in = jar.getInputStream(entry)) {
                    show(entry.getName(), version(in),
                            entry.getName().startsWith(
                                    "META-INF/versions/"));
                    count++;
                }
            }
            System.out.println("Class entries: " + count);
        }
    }
}
```

Run:

```bash
javac --release 24 ClassFile68Audit.java
java ClassFile68Audit App24.class

jar --create --file app24.jar App24.class
java ClassFile68Audit app24.jar
```

This program **reads headers only**; it does not deeply parse bytecode or verify integrity. Keep three limitations in mind:

1. **Multi-release JARs:** a major 69 class inside `META-INF/versions/25/` may be a variant intended **only for Java 25+**. Do not assume the entire JAR cannot run on Java 24 merely due to a version 25 entry; verify the `Multi-Release: true` manifest attribute and the actual base/variant class loaded.
2. **Nested/fat JARs:** Spring Boot's `BOOT-INF/lib/*.jar` entries **are not deeply scanned by this simple program**. Inspect nested dependencies separately or use a tool that supports nested archives.
3. **Shaded JARs:** ASM/Byte Buddy libraries may have been relocated into the final artifact. Reading class headers reveals only the class-file target, **not whether a transformer can handle class-file 68**.

Combine with:

```bash
jar --list --file app24.jar
jdeps --multi-release 24 --ignore-missing-deps app24.jar
```

`jdeps` assists static dependency analysis, **but does not execute annotation processors/agents/proxies**.

## 7. Annotation Processors: Java 23 Change Continues to Apply

**Since JDK 23**, `javac` **does not automatically discover and run annotation processors on the classpath** without explicit configuration. On JDK 24–27, when annotation processing is needed, supply options such as:

| Option | Purpose |
|---|---|
| `-processor com.example.MyProcessor` | Select a specific processor |
| `-processorpath` / `--processor-path` | Separate path for processors |
| `--processor-module-path` | Module path containing processors |
| `-proc:full` | Request processing **and** compilation |
| `-proc:only` | Run processing without compiling normal classes |
| `-proc:none` | Disable processing |
| `-XprintRounds` / `-XprintProcessorInfo` | Trace processors and processing rounds |

**Prefer a specific, reviewed processor path** over casually re-enabling arbitrary classpath scanning. If using `-proc:full` temporarily during migration, verify that the expected processors are actually found and executed.

Example when a valid processor JAR exists:

```bash
javac --release 24 \
    -processorpath libs/my-processor.jar \
    -XprintRounds -XprintProcessorInfo \
    -d out \
    src/demo/Example.java
```

The command assumes the JAR already exists and annotation definitions are on the compile classpath; it does **not** supply the JAR itself. With Maven/Gradle, configuring processors via the build tool is the more maintainable practice.

### 7.1. Separating Processor Errors from Class-File Parser Errors

| Component | Example failure when upgrading JDK | How to verify |
|---|---|---|
| **Lombok** | `NoSuchFieldError` / `NoSuchMethodError` in `com.sun.tools.javac.*` | Use a Lombok version announcing JDK support and run a clean rebuild |
| **MapStruct** | Missing `MapperImpl`, injection/mapper fails to initialize | Generated sources appear and mapper tests pass |
| **Dagger/AutoValue/AutoService** | Component/service metadata not generated | Generated types / `META-INF/services` match expectations |
| **QueryDSL/JPA** | Missing Q-types after clean build | Processor is invoked, generated Q classes are present |
| **Kotlin KAPT/KSP** | Kotlin compiler/processor plugin lacks new JDK support | Compatibility matrix for **Kotlin + plugin + JDK**, not just `javac` |
| **Groovy/Scala processors** | Compiler/AST transform embeds an old bytecode reader | Plugin/compiler version and clean build test |

**Lombok 1.18.38** announced JDK 24 support; **Lombok 1.18.48** announced support up to JDK 27 (at the time of writing). Use a newer maintained release, **do not downgrade to an old release just because you target class-file 68**. The same Lombok version must appear on both the compile dependency and processor path; IDE builds may use a separate compiler pipeline.

### 7.2. Clean Builds Are Mandatory Tests

If a project already had `target/generated-sources` or `build/generated` from an earlier build, **a processor failing to run** can be masked by stale generated files. Run a clean compile and verify:

- Logs confirm the processor actually ran.
- Generated sources/classes were freshly produced.
- No stale compilation caches or artifacts from a prior JDK are reused.
- Builds fail intentionally if generated code is absent; do not suppress errors or disable annotation processing just to "pass".

## 8. Maven Example: Compiler `release` and Annotation Processor Path

This is a **configuration snippet to integrate into an existing POM**, not a complete POM:

```xml
<properties>
    <maven.compiler.release>24</maven.compiler.release>
</properties>

<dependencies>
    <dependency>
        <groupId>org.projectlombok</groupId>
        <artifactId>lombok</artifactId>
        <version>1.18.48</version>
        <scope>provided</scope>
    </dependency>
</dependencies>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.16.0</version>
            <configuration>
                <release>24</release>
                <annotationProcessorPaths>
                    <path>
                        <groupId>org.projectlombok</groupId>
                        <artifactId>lombok</artifactId>
                        <version>1.18.48</version>
                    </path>
                </annotationProcessorPaths>
            </configuration>
        </plugin>
    </plugins>
</build>
```

`annotationProcessorPaths` specifies where the compiler locates processors and satisfies JDK 23+ requirements. If using MapStruct or other processors, add them per compatible version documentation, and **do not** turn Lombok into a runtime dependency for the whole application.

These versions are **examples published in 2026** and may evolve as projects update; lock versions via BOM/plugin management and organizational maintenance policies.

Verify:

```bash
mvn --version
mvn -B clean verify
mvn dependency:tree
```

`mvn --version` reflects the JVM **running Maven**. The compiler JDK may differ due to Maven Toolchains; verify the real `javac`/toolchain and run `javap` on generated classes. You **cannot** make JDK 21's `javac` compile `--release 24` merely by editing the POM.

**Maven Compiler Plugin is not the entire Maven build**: Surefire/Failsafe, Shade/Assembly, Spring Boot repackage, Kotlin/Scala plugins, codegen, and coverage must be tested individually.

## 9. Gradle: Aligning Wrapper, Daemon, Toolchain, and Processors

Example **`build.gradle.kts`** for the Java setup:

```kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(24)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(24)
}

dependencies {
    compileOnly("org.projectlombok:lombok:1.18.48")
    annotationProcessor("org.projectlombok:lombok:1.18.48")

    testCompileOnly("org.projectlombok:lombok:1.18.48")
    testAnnotationProcessor("org.projectlombok:lombok:1.18.48")
}
```

**Gradle 8.14+** is documented to support **running Gradle on JDK 24** (including daemon and Java toolchains); older versions may fail before compilation starts. From JDK 25–27, select matching newer Gradle releases; the compatibility matrix states **JDK 27 requires Gradle 9.8.0+ to run Gradle**.

Three versions must be distinguished:

1. **Wrapper/Gradle version**: output of `./gradlew --version`.
2. **Gradle daemon JVM**: the JDK running the build process, which can differ from the toolchain.
3. **Java toolchain/source target**: the compiler used and `options.release`.

Test commands:

```bash
./gradlew --version
./gradlew --no-daemon clean test

# Only if the project has a JaCoCo plugin/report task:
./gradlew --no-daemon jacocoTestReport
```

Gradle's `annotationProcessor` differs from `implementation`: placing a processor only on the runtime classpath **does not guarantee the compiler will invoke it**. For MapStruct, add the required annotation API library to `implementation` and the processor implementation to `annotationProcessor`. For Kotlin KAPT/KSP, use their dedicated configurations rather than assuming Java `annotationProcessor` handles them.

### 9.1. Building with JDK 24 While Targeting Java 21 Runtime

If Java 21 runtime compatibility is required, configure:

```kotlin
tasks.withType<JavaCompile>().configureEach {
    options.release.set(21)
}
```

You must still confirm all third-party classes/JARs run on Java 21, stick to Java 21-compatible APIs, and **test on a real Java 21 runtime**. Running the compiler/processors on JDK 24 does not mean the runtime uses JDK 24; a Java 21 app's class-file target is **65**.

## 10. Java Agents: A Separate Risk Set for Class-File 68

A **Java agent** can inspect/rewrite bytecode before classes are defined by the JVM, even when the application itself does not directly depend on ASM or Byte Buddy.

- **Startup agent**: `java -javaagent:agent.jar -jar app.jar`, loaded before `main` with `premain`/`Instrumentation`.
- **Dynamically loaded agent**: attached to a running JVM. **JEP 451 since JDK 21** emits warnings preparing to restrict dynamic attach in the future; attach warnings **are not** class-file 68 errors.
- **JVMTI/native agent**: verify native library ABI, JDK compatibility, native access privileges, and any bytecode transformations.

An APM/tracing agent might succeed at startup yet fail when a `@Controller`, ORM entity, or proxy **is loaded only after a specific endpoint is called**. Therefore, test **the exact production agent**, exercising startup, lazy loading, error paths, shutdown, and background jobs.

### 10.1. Example Agent That Only Reads Class Headers

Create file **`VersionAuditAgent.java`**:

```java
import java.lang.instrument.Instrumentation;

public final class VersionAuditAgent {
    public static void premain(String args, Instrumentation inst) {
        System.out.println("VersionAuditAgent enabled");

        inst.addTransformer((loader, name, redef, domain, bytes) -> {
            // Observe App24 in this lesson; DO NOT modify bytecode.
            if (!"App24".equals(name) || bytes == null
                    || bytes.length < 8) {
                return null;
            }

            int minor = ((bytes[4] & 255) << 8)
                    | (bytes[5] & 255);
            int major = ((bytes[6] & 255) << 8)
                    | (bytes[7] & 255);
            System.out.println(name + ": major=" + major
                    + ", minor=" + minor);
            return null;
        });
    }
}
```

Build the example on JDK 24 using POSIX shell, alongside `App24.java` from Section 6:

```bash
javac --release 24 VersionAuditAgent.java App24.java
printf 'Premain-Class: VersionAuditAgent\n' > agent-manifest.mf
jar cfm audit-agent.jar agent-manifest.mf VersionAuditAgent.class
java -javaagent:audit-agent.jar -cp . App24
```

Windows: create `agent-manifest.mf` with a plain text editor containing `Premain-Class: VersionAuditAgent` followed by **a trailing newline**, then run `jar cfm` and `java -javaagent:...`.

This agent **does not use ASM** and does not alter bytecode; it only demonstrates startup instrumentation and reports major 68. The fact that this example works **does not prove** your organization's Byte Buddy/APM/profiler agent works.

### 10.2. Distinguishing Agent-Related Errors

| Message | Nature |
|---|---|
| `Unsupported class file major version 68` in ASM/Byte Buddy | Transformer/parser does not yet support major 68 |
| `UnsupportedClassVersionError` from an older JVM | Runtime cannot load newer-target classes |
| Warning that an agent was loaded **dynamically** | JEP 451; check attach policy, not a class parser bug |
| `InaccessibleObjectException` | JPMS/deep reflection lacks necessary permission |
| Native access warning | JEP 472/JDK 24; JNI/JVMTI/FFM permissions, not class version |
| `sun.misc.Unsafe` warning | JEP 498/JDK 24; legacy code, unrelated to class format |
| `VerifyError` after transformation | Bytecode was rewritten incorrectly; investigate enhancer/agent |

When testing reliance on dynamic attach, you can pass **`-XX:-EnableDynamicAgentLoading` in staging/testing** to uncover paths that break when dynamic attach is disallowed. Startup `-javaagent` remains a separate mechanism. Do not enable restrictive/deny flags in production without evaluating operational tooling first.

**Do not use `--enable-preview`, `--add-opens`, or Byte Buddy version-check bypass flags** to "fix" an outdated bytecode parser. Select a vendor-supported agent/framework version on the target JDK, and audit the agent JAR as well (it has its own classpath/dependencies).

## 11. Mandatory CI/CD Matrix for Java 24 Applications

| Step | Required test | PASS criterion |
|---|---|---|
| Toolchain | Record full JDK vendor/build, Maven/Gradle wrapper, actual compiler | Matches expected JDK |
| Compilation | Clean compile, configured `--release`, no stale outputs | Zero compiler/plugin errors |
| Annotation processing | Lombok/MapStruct/Dagger/QueryDSL/KAPT/KSP (if used) | Processors run, generated files exist |
| Class-file audit | `javap`/audit tool on classes and JARs | Major/minor match policy; MR-JAR handled properly |
| Tests | JUnit, mocking/Byte Buddy, test classloader | Tests actually execute, none skipped |
| Coverage | JaCoCo/agent and coverage reports | Instrumentation/reporting succeeds without v68 errors |
| Framework | DI/AOP, ORM proxies, serialization, validation | Integration tests pass |
| Agent | Production tracing/APM/security/profiling agents | Startup + class transform + workload pass |
| Packaging | Shaded, fat/nested JAR, classpath, module path | **Final artifact** runs cleanly |
| Deployment runtime | Still-supported JDK, matching vendor/build, OS/CPU, native libs | E2E/canary/rollback ready |

**Two branches to keep separate:**

1. **Java 24 exploration:** compile with `--release 24` producing major 68 and run on JDK 24. Confirm every plugin/processor/agent handles major 68.
2. **Production deployment on a supported JDK:** re-run the entire pipeline on the production JDK, e.g., JDK 25 LTS or a newer vendor-supported JDK. Compiling source with JDK 27 targeting 27 normally yields **major 71**; do not use class 68 test results to assume the toolchain already supports v71.

A non-preview **class-file 68** can be loaded by compatible newer Java JVMs; however, a **68.65535 file using Java 24 preview** is bound strictly to Java 24 with `--enable-preview`.

### 11.1. Repeatable Execution Workflow

```text
Lock git commit + dependency locks/BOM + JDK image digest
                           |
                           v
Record java/javac/Maven/Gradle versions and full build
                           |
                           v
Clean compile + explicit annotation processor path
                           |
                           v
Audit generated code and class-file major/minor
                           |
                           v
Unit tests, mocking, coverage, AOP/ORM tests
                           |
                           v
Integration/E2E with production javaagents
                           |
                           v
Package final artifact, inspect nested/shaded JARs
                           |
                           v
Canary on target runtime + monitor metrics/logs
                           |
                           v
Promote or roll back the entire artifact bundle
```

Do not accept **BUILD SUCCESS** if tests/coverage were disabled, annotation processors failed to run, or an agent runs only in production while absent in staging.

## 12. Diagnosis and Verified Remediation Table

| Symptom | Common cause | Action |
|---|---|---|
| `Unsupported class file major version 68` | Outdated ASM, Groovy/Gradle plugin, Byte Buddy, or agent | Check stack trace, parser/shaded copy version; upgrade per vendor |
| JVM reports `UnsupportedClassVersionError` for major 68 | Runtime older than Java 24 | Run on an appropriate JDK or compile with a lower `--release` and check dependencies |
| `--release 24 not supported` | Actual compiler belongs to a JDK older than 24 | Fix Maven Toolchains/Gradle toolchain/JAVA_HOME |
| `NoSuchFieldError ... JCTree` | Lombok/processor relying on incompatible `javac` internals | Upgrade processor, clean build |
| Missing `MapperImpl` or Q-class | Processor did not run, stale generated outputs masked error | Enable explicit processor path, use debug rounds |
| Mockito/Byte Buddy mock creation fails | Incompatible Byte Buddy or attach/proxy constraints | Upgrade real dependency/agent, run tests on target runtime |
| JaCoCo errors while instrumenting classes | Coverage agent does not yet support class 68 | Upgrade JaCoCo, do not disable coverage to pass CI |
| Agent passes startup but endpoint fails | Lazy class instrumentation or outdated custom plugin | E2E/soak with real agent, analyze transform logs |
| Dynamic attach warning | JEP 451, not an unsupported class-file | Prefer startup agent if suitable, review attach need |
| Native-access warning | JEP 472, not class-file version | Grant targeted native access only where genuinely needed |
| `InaccessibleObjectException` | Framework reflecting into JPMS internals | Upgrade framework, configure narrow opens if needed |
| Plain JAR works, fat JAR fails | Nested/shaded dependency differs from test classpath | Inspect final artifact, repackage plugin, and nested libraries |
| Preview file `68.65535` fails on JDK 25 | Preview bound to version 24 | Port source to standardized API or remove preview |
| ASM override causes `NoSuchMethodError` | Classpath/plugin/shaded version conflict | Use vendor-validated BOM/version set |

**Locate the responsible component before tweaking JVM flags.** Bytecode library major 68 errors are not solved by `--add-opens`, `--enable-preview`, or upgrading an unrelated library.

## 13. Migration and Rollback Plan

1. **Lock the objective:** build with Java 24 to produce class 68, use the JDK 24 compiler to emit target 21 classes, or run on JDK 25+? Do not conflate the three goals.
2. **Inventory:** record framework/BOM, Maven/Gradle wrappers, plugins, processors, test instrumentation, agents, transitive dependencies, JNI, and runtime images.
3. **Upgrade build/test first:** ensure toolchain + annotation processors + coverage/proxy frameworks support the target JDK, then run a clean build.
4. **Inspect the final artifact:** check class versions (including MR-JARs), nested/fat/shaded libraries, module settings, and manifests.
5. **Test thoroughly:** unit, integration, coverage, agents, startup, lazy endpoints, backpressure, serialization, and custom runtimes.
6. **Release immutably:** lock JDK vendor/build, app artifact, agents, config, checksums/SBOM, and rollback target.
7. **Canary on real traffic:** watch error rate, startup, request p95/p99, memory/CPU, agent overhead, and classloading errors.
8. **Roll back the entire tested bundle:** do not revert only the app JAR while leaving an incompatible new agent or runtime in place.
9. **Maintain:** prefer a JDK receiving patches; update dependencies and re-run the compatibility matrix on every major JDK upgrade.

## 14. Exercises

1. Compile `App24.java` with `--release 24`, confirm `javap -verbose` reports major 68/minor 0. Recompile with `--release 21` and verify major 65.
2. Run `ClassFile68Audit` on a JAR containing `META-INF/versions/25`. Why does a major 69 entry not automatically prevent a multi-release JAR from running on JDK 24?
3. Distinguish the JVM running the Gradle daemon, the Java toolchain used to compile, and the Java runtime running tests; which JDK does Gradle 8.14 support, and when is Gradle 9.8+ required?
4. On an application using Lombok/MapStruct, run a clean build with an explicit processor path and inspect generated sources. Why does having only the annotation JAR on the classpath fail to guarantee processor execution since JDK 23+?
5. Trace Byte Buddy/ASM across transitive dependencies and agents. Why does upgrading the app's `asm` not fix ASM shaded inside a plugin?
6. Run `VersionAuditAgent` and then a real project agent. Why does a header-reading example succeeding **not prove** a third-party agent can transform class 68?
7. Contrast `UnsupportedClassVersionError` from an older JVM with `IllegalArgumentException: Unsupported class file major version 68` from a parser.
8. Design a CI matrix covering compile/processor/test/coverage/agent/fat JAR/runtime to migrate Java 24 to a still-supported JDK.
9. Explain why class version `68.65535` does not run on JDK 27 merely by adding `--enable-preview`.
10. Propose a rollout/canary/rollback plan when upgrading frameworks and bytecode libraries, backed by version/digest evidence.

## 15. Completion Checklist

- [ ] Understand **Java 24 class-file major 68**, Java 21=65, and Java 27=71.
- [ ] Understand preview minor 65535 and runtime version constraints.
- [ ] Distinguish Java runtime, Gradle/Maven daemon, compiler toolchain, and `--release`.
- [ ] Read class-file headers with `javap` and know MR-JAR/nested JAR caveats.
- [ ] Checked frameworks/transitive dependencies as well as plugins/agents embedding relocated ASM or Byte Buddy.
- [ ] Know that ASM 9.7.1, Byte Buddy 1.15.4, JaCoCo 0.8.13, and Lombok 1.18.38 are **initial milestones supporting class 68**, not versions to pin long-term.
- [ ] Know Gradle 8.14 supports a Java 24 daemon, and JDK 27 requires Gradle 9.8+.
- [ ] Know JDK 23+ requires explicit annotation processor configuration.
- [ ] Use `annotationProcessorPaths` (Maven) or `annotationProcessor` (Gradle).
- [ ] Run clean builds and actually verify generated sources/classes.
- [ ] Run unit, integration, mocking, coverage, and real agents on the target runtime.
- [ ] Do not confuse JEP 451 dynamic attach warnings with class 68 parsing errors.
- [ ] Do not use JVM flags as a substitute for upgrading outdated libraries.
- [ ] Maintain a CI matrix, canary/rollback, and a vendor-supported JDK.

## 16. Official and Current Sources

1. [Oracle JVMS Java 24 §4.1](https://docs.oracle.com/javase/specs/jvms/se24/html/jvms-4.html) — class-file major/minor structure.
2. [Oracle Java 24 ClassFile API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFile.html) — major 68/preview minor.
3. [OpenJDK JEP 484: Class-File API](https://openjdk.org/jeps/484) — standard Java 24 Class-File API.
4. [Oracle JDK 24 javac](https://docs.oracle.com/en/java/javase/24/docs/specs/man/javac.html) and [javap](https://docs.oracle.com/en/java/javase/24/docs/specs/man/javap.html) — `--release`, annotation processing, and bytecode inspection.
5. [Oracle JDK 23 Release Notes](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html) — annotation processing no longer runs implicitly without configuration.
6. [Inside Java — Annotation Processing Defaults](https://inside.java/2024/06/18/quality-heads-up/) — `-proc:full`, processor path.
7. [Gradle Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html) — Java 24–27 daemon/toolchains.
8. [Gradle 8.14 Release Notes](https://docs.gradle.org/8.14/release-notes.html) — Java 24 support.
9. [ASM Versions](https://asm.ow2.io/versions.html) — ASM 9.7.1 `Opcodes.V24`.
10. [Byte Buddy Compatibility](https://github.com/raphw/byte-buddy#java-version-compatibility) — Byte Buddy/JDK matrix.
11. [JaCoCo Change History](https://www.jacoco.org/jacoco/trunk/doc/changes.html) — 0.8.13 supports Java 24.
12. [Project Lombok Changelog](https://projectlombok.org/changelog) — Java 24 in 1.18.38, JDK 27 in 1.18.48.
13. [Spring Boot 3.4 Requirements](https://docs.spring.io/spring-boot/3.4/system-requirements.html) — framework compatibility milestones.
14. [Maven Compiler Plugin](https://maven.apache.org/plugins/maven-compiler-plugin/compile-mojo.html) — `release`, processor paths.
15. [OpenJDK JEP 451: Dynamic Agent Loading](https://openjdk.org/jeps/451) — distinguishing attach warnings from startup javaagents.
16. [OpenJDK JEP 472: JNI native access](https://openjdk.org/jeps/472) and [JEP 498: Unsafe memory access warnings](https://openjdk.org/jeps/498) — other migration warnings.
17. [Oracle Java 27 ClassFile API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html) — JDK 27 class major 71.
