# Java 11 — Testing Bytecode Libraries Against Current Class Files

**Topic:** Java 11 → **Dynamic Constants** (`CONSTANT_Dynamic`, often called *condy*). This lesson guides testing a library that reads, emits, or transforms bytecode — such as **ASM** — when it must handle both Java 11 class files containing dynamic constants and **class files from current JDKs**. Testing does not stop at "`ClassReader` throws no exception": it must preserve structure, semantics, and invariants after transformation, while distinguishing the ability to **read bytecode** from the ability of a **JVM to execute** that bytecode.

**Module Special Note:** Use only knowledge **still applicable today**, with no incubator or obsolete APIs. Examples are written compatible with **Java 11**; a Java 27 class-file fixture is **parsed by the library without attempting to execute it on an older JDK**. Library/format versions are stated explicitly so they can be updated for later releases.

**Lesson objectives:** You will learn how `CONSTANT_Dynamic` (tag 17) differs from `CONSTANT_InvokeDynamic` (tag 18); major/minor version milestones; how to build a parse/inspect/round-trip/transform/verify/load/execute matrix; how to use ASM 9.11.1 to emit and test dynamic constants in class file 55; how to read current class file 71; how to run Java and JUnit examples; and how to verify Maven configuration, guard against untrusted bytecode input, and set up multi-JDK CI.

## 1. Why Are "Current Class Files" a Problem for Bytecode Libraries?

A bytecode library may be deployed for an application running on Java 11 yet have to **analyze artifacts** produced by Java 17, 21, 25, 26, or 27. These are two **different** compatibility directions:

- **Java runtime running the library:** the JVM loading `org.objectweb.asm.*`, test suites, and build tools. A bytecode library can be written/compiled to run on Java 11.
- **Class-file format read by the library:** input bytes having a higher `major_version`. An up-to-date library can **read newer class files** on an older JVM without **loading those classes to execute**.
- **Class-file version emitted by the library:** `ClassWriter.visit(version, ...)` selects the output version. Picking version 71 does not turn JVM 11 into JVM 27.
- **Execution/verification capability:** the JVM must support the class major/minor, structures/bytecodes, and runtime APIs referenced by the class. Successful parsing alone is not enough.

Right example:

~~~text
JDK 11 + up-to-date ASM version
    | reads bytes of a major 71 class file
    v
ClassReader: can understand and analyze structure
    |
    +-- ClassWriter: can emit a major 71 class file
    |
    +-- JVM 11 defineClass(major 71): CANNOT execute
    |
    +-- JVM 27 defineClass(major 71): can execute if the class is valid,
                                      uses no features outside that runtime
~~~

Do **not** equate "the library supports Java 27 class files" with "the library can only run on JDK 27". Conversely, the fact that a library runs on JDK 27 **does not prove** it understands every new structure introduced in class file 71.

In real systems, these libraries sit underneath compiler plugins, coverage tools, Java agents, ORMs, mocking frameworks, proxy generators, dependency scanners, obfuscators, and static-analysis tools. An old ASM version pulled in via a transitive dependency can break reading new class files even when application source itself compiles cleanly.

## 2. Dynamic Constants `CONSTANT_Dynamic` Since Java 11

JEP 309 introduced **Dynamic Class-File Constants** in Java 11, i.e., class file **major 55**. The constant pool has an entry:

~~~text
CONSTANT_Dynamic_info {
    u1 tag;                         // 17
    u2 bootstrap_method_attr_index;
    u2 name_and_type_index;
}
~~~

Key points:

1. `tag = 17` indicates `CONSTANT_Dynamic`. Tag **18** is `CONSTANT_InvokeDynamic`, a related mechanism dedicated to **call sites** of the `invokedynamic` instruction.
2. A condy's `name_and_type_index` points to `CONSTANT_NameAndType` holding a **name and field descriptor** like `Ljava/lang/String;` or `I`; `invokedynamic` uses a **method descriptor** like `()Ljava/lang/String;`.
3. `bootstrap_method_attr_index` points into an entry of the class-level `BootstrapMethods` attribute. That entry contains a `MethodHandle` to the bootstrap method and static bootstrap arguments.
4. `ldc`/`ldc_w` can load dynamic constants of types other than `long/double`; `ldc2_w` fits dynamic constants with descriptor `J` or `D`.
5. The JVM **resolves a dynamic constant when used**, not necessarily immediately when reading/loading the class. The bootstrap method can execute, cause side effects, or throw errors at resolution time.
6. The JVM selects a resolution result for a dynamic constant in the runtime constant pool. If the bootstrap is invoked concurrently by multiple threads, never design around an assumption that "the bootstrap method strictly executes only once" under races; the chosen result is cached per the contract.
7. A dynamic constant can reference other static bootstrap arguments, including a nested dynamic constant; libraries must handle recursion, reference checks, and resource limits.

An `ldc` referencing a `ConstantDynamic` **is not** an ordinary Java access to a `static final` field. It has metadata in the constant pool and the JVM goes through the bootstrap mechanism upon resolution. However, once resolved, it represents a **constant value** for that entry in the runtime constant pool, not a callback re-invoked every time `ldc` runs.

### 2.1. Quick Comparison

| Property | `CONSTANT_Dynamic` | `CONSTANT_InvokeDynamic` |
| --- | --- | --- |
| Constant pool tag | **17** | **18** |
| Supported since | **class file 55 / Java 11** | **class file 51 / Java 7** |
| What entry represents | Constant value computed via bootstrap | Call site to invoke a method handle dynamically |
| `NameAndType` descriptor | **Field descriptor**, like `Ljava/lang/String;` | **Method descriptor**, like `()V` |
| Typical bytecode | `ldc`, `ldc_w`, `ldc2_w` | `invokedynamic` |
| Bootstrap result | Value compatible with constant type | `CallSite` compatible with method type |
| Bytecode inspection | `ConstantDynamic` in ASM's `visitLdcInsn` | ASM's `visitInvokeDynamicInsn` |

If a tool checks only `visitInvokeDynamicInsn` to detect "dynamic", it **will miss condy**. Conversely, seeing lambdas/`invokedynamic` in a class file does not prove tag 17 is present.

### 2.2. `BootstrapMethods` Is a Mandatory Part of Testing

A class with `CONSTANT_Dynamic` or `CONSTANT_InvokeDynamic` needs a properly structured `BootstrapMethods` attribute. If a tool rewrites bytecode and corrupts indices, method handles, or static arguments, a `ClassReader` might still parse partially, yet the JVM may fail verification/linking or error when resolving the constant.

Tests must observe at least:

- Name/descriptor of the condy.
- Bootstrap method handle: owner, name, descriptor, invocation kind.
- Count, order, and types of bootstrap arguments; nested dynamic constants when present.
- Presence and validity of `BootstrapMethods` after writing.
- `ldc` locations and stack/result types matching the method signature.
- Resolution when **executing a valid class file produced in the test**.

## 3. Current Class-File Versions as of November 2026

**Distinguish JDK releases from class-file majors.** Per the JVM Specification, a class file starts with a header having magic `0xCAFEBABE`, followed by `minor_version` and `major_version`. Key milestones:

| Java Release | Major | Testing Practice |
| --- | ---: | --- |
| Java 8 | **52** | Test backward compatibility if Java 8 artifacts are still required; do **not** emit condy into class 52. |
| Java 11 | **55** | Minimum version for `CONSTANT_Dynamic` / JEP 309. |
| Java 17 | **61** | A common LTS JDK milestone tested in CI. |
| Java 21 | **65** | A common LTS JDK milestone tested in CI. |
| Java 25 | **69** | September 2025 release. |
| Java 26 | **70** | March 2026 release. |
| Java 27 | **71** | **September 2026 release; current major at time of writing.** |

**Java 28 is in development** at the time of writing, not a current GA Java SE release. ASM 9.11.1 includes `Opcodes.V28` for class file 72 per its release notes, yet that **does not mean every preview feature of Java 28 is already supported**. As Java continues releasing new versions, check **the JVM Specification and library release notes**, rather than treating a historical table as a permanent ceiling.

### 3.1. Minor Version and Preview

- The header consists of `u4 magic; u2 minor_version; u2 major_version`, in **big-endian** order.
- For class file major **56 and above**, minor is normally **0** or **65535**.
- `minor = 65535` marks a class file relying on **preview features** of that exact Java release.
- A preview class file of major `M` **cannot** be loaded on a newer JDK merely by passing `--enable-preview` on the newer JDK. It is only compatible with the exact release `M` JVM with preview enabled.
- Thus testing "the library reads `71.65535`" and testing "JDK 27 runs `71.65535`" are **two separate layers**; a library may parse bytes without understanding preview semantics.

Never attempt to "fix" a preview class by manually changing minor `65535` to `0`. Doing so erases an important compatibility marker **without** converting features into valid non-preview structures.

### 3.2. Reading the Header Manually for Diagnostics

~~~java
static int major(byte[] bytes) {
    if (bytes.length < 8 ||
        (bytes[0] & 255) != 0xCA ||
        (bytes[1] & 255) != 0xFE ||
        (bytes[2] & 255) != 0xBA ||
        (bytes[3] & 255) != 0xBE) {
        throw new IllegalArgumentException("Not a class file");
    }
    return (bytes[6] & 255) << 8 | (bytes[7] & 255);
}
~~~

This is a **standalone logical Java method**, not a full class-file parser. `bytes[4..5]` is minor; `bytes[6..7]` is major. `major` checks only the **version header**, without proving the constant pool, methods, frames, or attributes are valid. Never load an untrusted class just to "check its version".

## 4. Four Distinct Questions When Upgrading a Bytecode Library

| Question | What to Verify | Example Valid Outcome |
| --- | --- | --- |
| Can the runtime execute the **tool**? | Java bytecode version of the ASM/test app library itself. | Tool built with `--release 11` runs on JDK 11+. |
| Can the tool **read** new classes? | `ClassReader` understands major, constant tags, attributes. | ASM 9.11.1 reads a major 71 fixture. |
| Can the tool **rewrite** while preserving semantics? | `ClassWriter`, frames, attributes, condy/`BootstrapMethods`. | Class file 55 still has `ConstantDynamic` after round-trip. |
| Can the JVM **load/run** the output? | Runtime version, verifier, symbol resolution, bootstrap. | Java 11+ runs valid class 55; Java 11 cannot run class 71. |

Never design a single test `assertDoesNotThrow(new ClassReader(bytes))` and claim full support for current class files. A parser can read the header yet fail on later passes, drop attributes, or transform frames incorrectly.

**If a tool only reads for analysis, you do not need to execute** the new class file. **If a tool performs instrumentation/agent rewriting, running the transformed class is mandatory** on a JVM supporting the target version.

## 5. Choosing Current ASM Over Outdated Versions

As of **November 7, 2026**, the published stable ASM release is **9.11.1** (October 17, 2026). Release notes include bug/regression fixes and resource-control changes when processing class files. ASM 9.11 added `V28` recognition and hardening around `BootstrapMethods`, recursion, code length, and analyzers.

Common modules:

| Artifact | When Needed |
| --- | --- |
| `org.ow2.asm:asm` | `ClassReader`, `ClassWriter`, `ClassVisitor`, `MethodVisitor`, `ConstantDynamic`, `Handle`. |
| `org.ow2.asm:asm-tree` | When tree structures `ClassNode`/`MethodNode` are needed for inspection/transformation. |
| `org.ow2.asm:asm-util` | `CheckClassAdapter`, `TraceClassVisitor`, text diagnostics/ASMifier. |
| `org.ow2.asm:asm-analysis` | Frame analysis, data-flow, and certain bytecode checks. |
| `org.ow2.asm:asm-commons` | Adapters and convenient transform utilities; has its own dependencies. |

Keep the **same version** across related ASM artifacts and the actual dependency graph. A tool may pull ASM through Byte Buddy, a compiler plugin, or a coverage agent; **upgrading ASM directly does not guarantee** a shaded copy hidden inside another dependency is upgraded too.

**Dependency-checking commands:**

~~~bash
mvn dependency:tree
mvn dependency:tree -Dincludes=org.ow2.asm
~~~

With Gradle, check `dependencyInsight` for each configuration. For Java agents or fat JARs/shading, inspect relocated libraries too, not only the Maven dependency tree. Do not use the JDK's `jdk.internal.org.objectweb.asm` as a public API: it is an internal package, unstable across Java 11→27.

### 5.1. When Must ASM Be Upgraded?

- A newer compiler/JDK begins emitting a class major that the current version does not yet support.
- New attribute/constant-pool/preview forms appear that the tool must **understand and preserve**.
- Release notes cite bugs in the verifier, writer, analyzer, recursion, crashes, OOM, or hardening affecting your inputs.
- The tool throws `IllegalArgumentException: Unsupported class file major version ...` when analyzing valid artifacts from a newer version.
- Unusual class files appear from agents, obfuscators, Kotlin/Scala compilers, generators, or Java toolchains.

**Upgrade dependencies only after re-running the test matrix.** Never assume "newer version" means transformation output is always accurate if your own adapters or plugins still call APIs against older contracts.

## 6. Illustrative Maven Configuration, Targeting Java 11

Example standalone project with two Java files below: demo source in `src/main/java/CondyCompatibilityDemo.java`, tests in `src/test/java/CondyCompatibilityDemoTest.java`. The Maven config uses `--release 11`, ASM 9.11.1, and JUnit Jupiter 5.13.4 (a JUnit 5 version compatible with Java 11). In real Maven/CI setups, manage versions centrally and update dependencies per organizational policy.

**File `pom.xml`:**

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>example</groupId>
  <artifactId>condy-compatibility-test</artifactId>
  <version>1.0.0</version>
  <properties>
    <maven.compiler.release>11</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>
  <dependencies>
    <dependency>
      <groupId>org.ow2.asm</groupId>
      <artifactId>asm</artifactId>
      <version>9.11.1</version>
    </dependency>
    <dependency>
      <groupId>org.junit.jupiter</groupId>
      <artifactId>junit-jupiter</artifactId>
      <version>5.13.4</version>
      <scope>test</scope>
    </dependency>
  </dependencies>
  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.14.1</version>
      </plugin>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-surefire-plugin</artifactId>
        <version>3.5.4</version>
      </plugin>
    </plugins>
  </build>
</project>
~~~

This is a **POM usable to run the demo and JUnit** when Maven, network/cached dependencies, and a suitable JDK are available. Maven/JUnit are not bundled in Java SE. `maven.compiler.release=11` ensures the project source/classes target 11; ASM is still able to **emit bytes of a major 71 class in memory** for parser testing.

This configuration omits full production plugins (coverage, lint, repository mirrors, checksum enforcement). In mirror or offline environments, provision artifacts through internal procedures before running.

## 7. Complete Java 11 Program: Emitting Condy, Round-Tripping, and Reading Class File 71

This demo uses **two separate fixtures**:

- **`CondyFixture` major 55**: built by ASM with a `CONSTANT_Dynamic` named `ticket`, descriptor `Ljava/lang/String;`, and bootstrap method in the demo class. It is tested for parsing, round-tripping, and **execution** on the currently running JVM (provided the JVM supports Java 11).
- **`ModernClassFileFixture` major 71**: built by ASM 9.11.1 with a static method `number()` returning 7, **parsed and round-tripped only** in the demo. Do not attempt `defineClass` on JVM 11/17/21/24 because those JVMs do not support major 71.

In the condy fixture, a method has bytecode `ldc dynamicConstant; areturn`. The bootstrap returns `"value:ticket"` and counts calls. The program uses two separate class loaders to define **two independent classes with the same name**, then calls each class twice; each class's first bootstrap result is cached, so the total count along the tested execution path is 2.

**File `CondyCompatibilityDemo.java`:**

~~~java
import java.lang.invoke.MethodHandles;
import java.lang.reflect.Method;
import java.util.concurrent.atomic.AtomicInteger;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassVisitor;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.ConstantDynamic;
import org.objectweb.asm.Handle;
import org.objectweb.asm.MethodVisitor;
import org.objectweb.asm.Opcodes;

public final class CondyCompatibilityDemo {
    private static final AtomicInteger BOOTSTRAP_CALLS =
        new AtomicInteger();

    private CondyCompatibilityDemo() {}

    public static String bootstrap(MethodHandles.Lookup lookup,
            String name, Class<?> type) {
        if (!"ticket".equals(name) || type != String.class) {
            throw new IllegalArgumentException("Unexpected condy");
        }
        BOOTSTRAP_CALLS.incrementAndGet();
        return "value:" + name;
    }

    static byte[] makeCondy() {
        ClassWriter writer = new ClassWriter(0);
        writer.visit(Opcodes.V11,
            Opcodes.ACC_PUBLIC | Opcodes.ACC_SUPER,
            "CondyFixture", null, "java/lang/Object", null);

        Handle bootstrap = new Handle(
            Opcodes.H_INVOKESTATIC,
            "CondyCompatibilityDemo",
            "bootstrap",
            "(Ljava/lang/invoke/MethodHandles$Lookup;" +
            "Ljava/lang/String;Ljava/lang/Class;)Ljava/lang/String;",
            false);
        ConstantDynamic value = new ConstantDynamic(
            "ticket", "Ljava/lang/String;", bootstrap);

        MethodVisitor method = writer.visitMethod(
            Opcodes.ACC_PUBLIC | Opcodes.ACC_STATIC,
            "value", "()Ljava/lang/String;", null, null);
        method.visitCode();
        method.visitLdcInsn(value);
        method.visitInsn(Opcodes.ARETURN);
        method.visitMaxs(1, 0);
        method.visitEnd();
        writer.visitEnd();
        return writer.toByteArray();
    }

    static byte[] makeCurrentVersionFixture() {
        ClassWriter writer = new ClassWriter(0);
        writer.visit(Opcodes.V27,
            Opcodes.ACC_PUBLIC | Opcodes.ACC_SUPER,
            "ModernClassFileFixture", null, "java/lang/Object", null);
        MethodVisitor m = writer.visitMethod(
            Opcodes.ACC_PUBLIC | Opcodes.ACC_STATIC,
            "number", "()I", null, null);
        m.visitCode();
        m.visitIntInsn(Opcodes.BIPUSH, 7);
        m.visitInsn(Opcodes.IRETURN);
        m.visitMaxs(1, 0);
        m.visitEnd();
        writer.visitEnd();
        return writer.toByteArray();
    }

    static int major(byte[] bytes) {
        if (bytes.length < 8
                || (bytes[0] & 255) != 0xca
                || (bytes[1] & 255) != 0xfe
                || (bytes[2] & 255) != 0xba
                || (bytes[3] & 255) != 0xbe) {
            throw new IllegalArgumentException("Not a class file");
        }
        return (bytes[6] & 255) << 8 | (bytes[7] & 255);
    }

    static int countDynamicLdc(byte[] bytes) {
        final int[] found = {0};
        new ClassReader(bytes).accept(
            new ClassVisitor(Opcodes.ASM9) {
                @Override
                public MethodVisitor visitMethod(
                        int access, String name, String desc,
                        String signature, String[] exceptions) {
                    return new MethodVisitor(Opcodes.ASM9) {
                        @Override
                        public void visitLdcInsn(Object value) {
                            if (value instanceof ConstantDynamic) {
                                found[0]++;
                            }
                        }
                    };
                }
            },
            ClassReader.SKIP_DEBUG | ClassReader.SKIP_FRAMES);
        return found[0];
    }

    static byte[] roundTrip(byte[] source) {
        ClassWriter writer = new ClassWriter(0);
        new ClassReader(source).accept(writer, 0);
        return writer.toByteArray();
    }

    static final class FixtureLoader extends ClassLoader {
        FixtureLoader() {
            super(CondyCompatibilityDemo.class.getClassLoader());
        }
        Class<?> defineFixture(byte[] bytes) {
            return defineClass("CondyFixture", bytes, 0, bytes.length);
        }
    }

    static String runTrustedCondy(byte[] bytes) throws Exception {
        Class<?> fixture = new FixtureLoader().defineFixture(bytes);
        Method method = fixture.getMethod("value");
        String first = (String) method.invoke(null);
        String second = (String) method.invoke(null);
        if (!first.equals(second)) {
            throw new AssertionError("Condy changed within class");
        }
        return first;
    }

    public static void main(String[] args) throws Exception {
        byte[] oldClass = makeCondy();
        byte[] oldRoundTrip = roundTrip(oldClass);
        byte[] modern = makeCurrentVersionFixture();
        byte[] modernRoundTrip = roundTrip(modern);

        if (major(oldClass) != 55
                || countDynamicLdc(oldClass) != 1
                || countDynamicLdc(oldRoundTrip) != 1
                || major(modern) != 71
                || major(modernRoundTrip) != 71
                || !"ModernClassFileFixture".equals(
                    new ClassReader(modernRoundTrip).getClassName())) {
            throw new AssertionError("Bytecode compatibility failed");
        }

        String first = runTrustedCondy(oldClass);
        String second = runTrustedCondy(oldRoundTrip);
        if (!"value:ticket".equals(first)
                || !first.equals(second)
                || BOOTSTRAP_CALLS.get() != 2) {
            throw new AssertionError("Condy resolution failed");
        }

        System.out.println("condy.major=" + major(oldClass));
        System.out.println("condy.ldc.dynamic=" +
            countDynamicLdc(oldClass));
        System.out.println("condy.roundtrip.ldc.dynamic=" +
            countDynamicLdc(oldRoundTrip));
        System.out.println("condy.result=" + first);
        System.out.println("condy.bootstrap.calls=" +
            BOOTSTRAP_CALLS.get());
        System.out.println("current.major=" + major(modern));
        System.out.println("current.reader.name=" +
            new ClassReader(modernRoundTrip).getClassName());
        System.out.println("current.roundtrip.major=" +
            major(modernRoundTrip));
        System.out.println(
            "current.execution=SKIPPED_REQUIRES_JDK_27");
    }
}
~~~

**Commands with the Maven project from Section 6:**

~~~bash
mvn -q test
# When only running main and ASM classpath is already complete:
# Linux/macOS: java -cp "target/classes:/path/to/asm-9.11.1.jar" CondyCompatibilityDemo
# Windows:     java -cp "target/classes;C:\path\to\asm-9.11.1.jar" CondyCompatibilityDemo
~~~

To run directly without creating a Maven project, download ASM 9.11.1 into an appropriate library folder and run:

~~~bash
# Linux/macOS
javac --release 11 -cp "lib/asm-9.11.1.jar" CondyCompatibilityDemo.java
java -cp ".:lib/asm-9.11.1.jar" CondyCompatibilityDemo
~~~

On Windows, replace the `:` classpath separator with `;`:

~~~powershell
javac --release 11 -cp "lib\asm-9.11.1.jar" CondyCompatibilityDemo.java
java -cp ".;lib\asm-9.11.1.jar" CondyCompatibilityDemo
~~~

**Verified stdout with ASM 9.11.1:**

~~~text
condy.major=55
condy.ldc.dynamic=1
condy.roundtrip.ldc.dynamic=1
condy.result=value:ticket
condy.bootstrap.calls=2
current.major=71
current.reader.name=ModernClassFileFixture
current.roundtrip.major=71
current.execution=SKIPPED_REQUIRES_JDK_27
~~~

The program compiled with `javac --release 11` and ran successfully on **JDK 24** with ASM 9.11.1. `--release 11` verifies that the **demo's** source/API/bytecode are Java 11-compatible; the test machine had JDK 24, so **running `main` directly on a Java 11 JVM or executing fixture 71 on JDK 27 was not directly verified here**. Those two distinct runtimes belong in the corresponding CI matrix.

### 7.1. Why Is `condy.bootstrap.calls=2`?

- `oldClass` and `oldRoundTrip` share the logical name `CondyFixture` yet are defined through **two different class loaders**, making them two distinct runtime classes.
- Each class has a `CONSTANT_Dynamic` referenced by `value()`. In this sequential execution path, two calls to `value()` on the same class reuse the same resolution result.
- Thus the global counter in the bootstrap increments once per class; total **2**.
- If designing a multithreaded test resolving the same condy concurrently, do not assert the physical bootstrap callback runs strictly once; the JVM can let multiple threads run the bootstrap competitively and pick one result.

### 7.2. Why Scan Only with `SKIP_FRAMES` in `countDynamicLdc`?

`countDynamicLdc` only needs to **observe `visitLdcInsn`**, not analyze control flow or rewrite the class. Skipping debug/frames during scanning saves work. **Do not copy the `SKIP_FRAMES` flag carelessly into a transformation pipeline**: if you alter method control flow and re-emit without preserving/recomputing `StackMapTable` accurately, the JVM may throw `VerifyError`. In the demo's `roundTrip`, `ClassReader.accept(writer, 0)` preserves data the writer needs for a simple round-trip.

### 7.3. Why Use `Opcodes.V11` and `Opcodes.V27`?

`Opcodes.V11` writes header **major 55**, where tag 17 is permitted. `Opcodes.V27` writes header **major 71**, matching Java 27. ASM 9.11.1 supports writing/reading this class-file version while `CondyCompatibilityDemo`'s orchestration code still compiles targeting 11. **Creating major 71 bytes differs from executing them.**

The class 71 fixture is very simple: it **uses no Java 27-exclusive language features**, apart from setting major 71. This is a header/parser/round-trip test, **not proof that a tool understands every new attribute, preview feature, or complex bytecode of Java 27**. Real-world corpora are needed.

## 8. JUnit Jupiter: Three Tests That Run Offline After Downloading Dependencies

Place the class below in `src/test/java/CondyCompatibilityDemoTest.java` (same default package as the demo). It checks:

1. Condy persists before/after rewriting and the bootstrap value still executes cleanly.
2. The parser reads/writes a major 71 class without loading that class on an older JDK.
3. A header with invalid magic is rejected by our validation rather than silently treating the input as a valid class.

~~~java
import org.junit.jupiter.api.Test;
import org.objectweb.asm.ClassReader;
import static org.junit.jupiter.api.Assertions.*;

class CondyCompatibilityDemoTest {
    @Test
    void condyPreservedByReadWriteRoundTrip() {
        byte[] source = CondyCompatibilityDemo.makeCondy();
        byte[] copied = CondyCompatibilityDemo.roundTrip(source);
        assertEquals(55, CondyCompatibilityDemo.major(source));
        assertEquals(1,
            CondyCompatibilityDemo.countDynamicLdc(source));
        assertEquals(1,
            CondyCompatibilityDemo.countDynamicLdc(copied));
        assertEquals("value:ticket",
            assertDoesNotThrow(() ->
                CondyCompatibilityDemo.runTrustedCondy(copied)));
    }

    @Test
    void parserUnderstandsCurrentJava27ClassFileWithoutLoadingIt() {
        byte[] modern =
            CondyCompatibilityDemo.makeCurrentVersionFixture();
        byte[] copied = CondyCompatibilityDemo.roundTrip(modern);
        assertEquals(71, CondyCompatibilityDemo.major(modern));
        assertEquals(71, CondyCompatibilityDemo.major(copied));
        assertEquals("ModernClassFileFixture",
            new ClassReader(copied).getClassName());
    }

    @Test
    void badMagicRejectedByOurValidation() {
        byte[] damaged = CondyCompatibilityDemo.makeCondy();
        damaged[0] = 0;
        assertThrows(IllegalArgumentException.class,
            () -> CondyCompatibilityDemo.major(damaged));
    }
}
~~~

Command:

~~~bash
mvn -q test
~~~

**Verified Surefire report results in the test environment:**

~~~text
Tests run: 3
Failures: 0
Errors: 0
Skipped: 0
~~~

JUnit/Surefire log formatting may vary by version; **the test counts are what matter**. This test suite actually compiled and ran in a temporary Maven project separate from the main repository. When adding more tests, the counts will change.

**Suite limitations:** it lacks malformed `BootstrapMethods`, preview cases, an actual Java 11 JVM, `ClassWriter` frame recomputation, new Java 27 attributes, diverse toolchains, and stress/fuzz cases. Those belong in the test layers below—do not "infer a full pass" from 3 unit tests.

## 9. Ordered QA Layers to Apply

For any tool reading or transforming bytecode, separate these layers:

| Layer | Action | What It Catches |
| --- | --- | --- |
| **1. Header** | Check magic, minor/major, length, and byte budget. | Non-class files, out-of-range versions. |
| **2. Parse** | `new ClassReader(bytes)` then `accept(visitor, ...)`. | Unknown tags, structural errors, unsupported class major. |
| **3. Semantic inspect** | Record name, super, interfaces, methods, code, condy, and attributes. | Lost tag 17, wrong descriptors/handles/metadata. |
| **4. Round-trip** | `ClassReader → ClassWriter → ClassReader`. | Structure lost after re-emitting. |
| **5. Transform** | Apply real instrumentation; inspect output. | Broken stack effects, frames, bootstrap references. |
| **6. Static verifier** | ASM `CheckClassAdapter` / appropriate analysis. | Certain bytecode, stack/local/frame errors. |
| **7. JVM load/verify** | `defineClass` **only on trusted fixtures** on a matching-version JVM. | `ClassFormatError`, `VerifyError`, `UnsupportedClassVersionError`. |
| **8. Execution** | Invoke methods, resolve condy, measure results/side effects. | `BootstrapMethodError`, wrong values, runtime failures. |
| **9. CI matrix** | Run appropriate layers across multiple JDKs/toolchains. | Regressions on specific JDKs or generators. |

Never "skip silently" cases that cannot run. Explicitly record `PARSE_PASS`, `ROUNDTRIP_PASS`, `EXECUTION_SKIPPED_UNSUPPORTED_JVM`, or `EXECUTION_FAIL` instead of an uncontextualized boolean `supported=true`.

## 10. Test Corpora Must Include Real Classes, Not Only Self-Generated Fixtures

A fixture generated by the very library under test is a **smoke test**, not proof of interoperability with other compilers or producers. Maintain a corpus with documented origins and build recipes:

- Classes compiled by `javac --release 11` from normal source; major 55 conformance.
- Condy classes from a pinned ASM generator with verified bootstrap args and `ldc` methods.
- Java 17/21/25/26/27 classes built by `javac` from **the real toolchain** when licensed JDKs are available—never fake a major by editing header bytes and pretending it is a real compiler class.
- Artifacts generated by Kotlin, Scala, Groovy, or other bytecode libraries **if actually present in the product**.
- Classes containing `invokedynamic`, method handles, annotations, generic signatures, module metadata, nestmates, records, permitted subclasses, and version-appropriate attributes.
- Preview classes from the matching JDK/version in an isolated suite, only if the product actively supports preview.
- Classes genuinely instrumented by the agent/coverage/mock framework versions in use.
- Classes with large constant pools, many methods, nested condys, many bootstrap args, and frame/exception-table edge cases.
- Negative corpus: truncated constant pools, invalid indices, missing/broken `BootstrapMethods`, excessive lengths, unsupported versions, malformed descriptors, throwing bootstraps, and deeply nested inputs.

**For each fixture record:** origin, JDK/compiler version, compiler flags, SHA-256, major/minor, expected traits, and rationale. Do not trust a filename like `"Java27.class"` as proof of version; inspect the header.

### 10.1. Do Not Compare Only Bytes Before and After Round-Trip

`ClassWriter` can alter **constant-pool ordering**, indices, attribute layouts, or representations while preserving semantics. `assertArrayEquals(input, output)` is a useful **binary reproducibility** test when required by a product, yet **not a general requirement** for a valid round-trip.

Prefer asserting semantic invariants:

~~~text
Input:
  major = 55, class = CondyFixture
  method value()Ljava/lang/String;
  LDC(ConstantDynamic name="ticket", desc="Ljava/lang/String;")
  bootstrap owner/method/descriptor

Output:
  major = 55, class = CondyFixture
  same method signature and type semantics
  still retains same condy and bootstrap contract
  loads/verifies/runs cleanly on JVM 11+
~~~

Nor should you compare only names/major while forgetting **behavior**: two classes with identical basic metadata can still return wrong data or throw when the bootstrap resolves.

## 11. Raising Difficulty: Malformed Condy and Negative Tests

Several cases need dedicated tests (not included in the short demo):

| Input | Expected Tool / Test Behavior |
| --- | --- |
| `CONSTANT_Dynamic` in a major **54** class file | Invalid format for that version; do not claim validity merely because the parser read bytes. |
| `CONSTANT_Dynamic` with invalid field descriptor | Reject/flag invalid; JVM verification/linking will fail. |
| Bootstrap method index outside `BootstrapMethods` table | Detect malformed class. |
| Inaccessible bootstrap handle/symbol | JVM may report link/resolution errors; do not turn into fake success. |
| Bootstrap returns wrong-typed value | Error at resolution; preserve cause and constant name, do not log secrets. |
| Bootstrap throws exception | May produce `BootstrapMethodError` per linkage rules; tests should not depend on exact message text. |
| Cyclically nested dynamic constant | Defined resolution failure rule; tool must enforce recursion limits and handle safely. |
| Truncated class bytes or forged attribute length | Parser must reject within byte/resource budgets. |
| Major higher than library supports | Fail clearly: unsupported class version; never "patch" major downward to pass. |
| Minor `65535` preview from another release | Do not try loading with an arbitrary JVM or a newer release's preview. |

**Note on exception types:** `ClassReader` is a library parser, whereas `ClassFormatError`, `VerifyError`, `BootstrapMethodError`, and `UnsupportedClassVersionError` arise at different JVM stages. Do not assert a single exception class from `ClassReader` for every input that the JVM would reject at another stage.

### 11.1. Never "Fix" a Class File by Changing the Major Header

Changing two major bytes from 71 to 55 can make a class look like it targets Java 11 while still containing constant tags, attributes, method descriptors, or bytecodes forbidden in version 55. **That is neither backporting nor cross-compiling**. To be JDK 11 compatible, the compiler/generator must genuinely emit classes conforming to the target 11 JVM spec, replace newer runtime APIs, transform structures validly, and test on JVM 11.

### 11.2. Binary Fuzzing Differs from Intentional Class Fixtures

Negative tests can mutate a byte in a class file or craft bad lengths to test parsers; those are **intentionally malformed inputs**, not semantic oracles for valid classes. Configure timeouts, memory budgets, recursion limits, and isolate fuzz workers so tests do not turn into a CI denial-of-service.

## 12. Reading/Writing Frames Correctly During Code Instrumentation

For tools modifying methods, **`StackMapTable`** and the control-flow graph are especially critical. Common mistakes:

- Inserting instructions or adding branches without updating `max_stack`, `max_locals`, and frames.
- Dropping `StackMapTable` on classes verified under modern class versions.
- Using `ClassReader.SKIP_FRAMES` in a transform pipeline without a frame-recomputation strategy.
- Using `ClassWriter.COMPUTE_FRAMES` when the class loader cannot locate dependencies of the class being analyzed.
- Remapping class/interface/descriptor names while overlooking `ConstantDynamic` bootstrap handles, method types, or nested args.
- Modifying method bytecode while leaving signatures or exception tables inconsistent.

**Strategy:** For transforms preserving control flow, use visitors that preserve frames/attributes. For transforms altering control flow, build a pipeline that recomputes frames, test with `CheckClassAdapter`, and load on the target JVM. If using `COMPUTE_FRAMES`, check how `ClassWriter` resolves common superclasses: never let analyzing untrusted input classes trigger **automatic loading/execution of untrusted classes** inside a production JVM.

**ASM verification:** `asm-util` provides `CheckClassAdapter`; some modes rely on `asm-tree`/`asm-analysis`. When using them, declare the matching modules, align versions, and validate outputs on a real JVM. **Passing `CheckClassAdapter` ≠ runnable on the JVM** — it is a defensive layer, not a substitute for the verifier and execution tests.

## 13. Issues When Instrumenting Libraries Containing Condy

When writing transformers, visitors must handle:

- `visitLdcInsn(Object value)` with `value instanceof ConstantDynamic`, rather than assuming every `LDC` holds only `String`, `Integer`, `Type`, or `Handle`.
- `ConstantDynamic.getName()` and `getDescriptor()`; field descriptors can be valid primitives or references.
- `getBootstrapMethod()` and `getBootstrapMethodArgumentCount()`/`getBootstrapMethodArgument(i)`; arguments can hold other loadable values, including nested condy.
- Remapping bootstrap handle owners/descriptors when renaming packages/classes.
- Ensuring bootstrap owner/method exist and are accessible in the right module/class-loader context.
- Maintaining the proper class version: tag 17 is invalid for output major 52 or 54.
- Testing error paths when the bootstrap resolves lazily, not only after visitor parsing finishes.

**Illustrative** inspector example inside `MethodVisitor`:

~~~java
@Override
public void visitLdcInsn(Object value) {
    if (value instanceof ConstantDynamic) {
        ConstantDynamic d = (ConstantDynamic) value;
        System.out.println(d.getName() + " : " +
            d.getDescriptor());
        Handle handle = d.getBootstrapMethod();
        System.out.println(handle.getOwner() +
            "." + handle.getName());
        for (int i = 0;
             i < d.getBootstrapMethodArgumentCount(); i++) {
            Object arg = d.getBootstrapMethodArgument(i);
            inspectArgWithDepthLimit(arg);
        }
    }
    super.visitLdcInsn(value);
}
~~~

This is an **illustrative snippet**, not a standalone program; `inspectArgWithDepthLimit` must be implemented by the application with a **depth/node budget**. `ConstantDynamic` can nest; never recurse unboundedly on untrusted input. When code sits directly inside a `MethodVisitor` with no delegate, `super.visitLdcInsn` forwards only if the visitor has an appropriate delegate configured.

## 14. Modern JDK Class-File APIs and the Java 11 Lesson

Besides ASM, recent JDKs include a **standard class-file API** in `java.lang.classfile`. It is a modern option worth evaluating in modules running on supporting JDKs; **it does not exist in Java 11**. Because this lesson targets Java 11, examples use ASM instead of `java.lang.classfile.ClassFile`.

**How to decide:**

- If **the runtime must be Java 11**, use a Java 11-compatible bytecode library (such as a maintained ASM version) and test class-file majors separately.
- If upgrading **runtime/build tooling** to a recent JDK, you can evaluate `java.lang.classfile` for parsing/transforming if its API and features fit; still test outputs and semantic invariants.
- Never import `java.lang.classfile` into `--release 11` source: compilation will fail because the API is not in that target.
- Do not confuse the newer JDK's class-file API with an older JVM's ability to execute newer class majors. **Parser API and JVM-supported bytecode are two separate things**.

If your tool has a plugin running on JDK 11 yet analyzes JDK 27 artifacts, the standard choice remains an up-to-date **user-space library** with security/compatibility checks per release.

## 15. Recommended CI Matrix

Instead of "one `mvn test` job on one JDK is enough", split testing by **runtime** and **input/output format**:

| Test Suite | Runner JDK | Fixture | Expectation |
| --- | --- | --- | --- |
| Core condy parse/rewrite | 11 | major 55 | PASS; reads and preserves `ConstantDynamic`. |
| Core condy execute | 11 | major 55 | PASS if bootstrap/bytecode/APIs use Java 11 only. |
| Core condy execute | 17, 21, 25, 27 | major 55 | PASS, across target versions in CI. |
| Current parser | 11 or 17/21 | major 71 | PASS **parse/inspect/round-trip** via sufficiently new ASM, no `defineClass`. |
| Current execute | 27 | major 71 | PASS if fixture is valid and uses features supported by JVM 27. |
| Preview class test | Exact release producing preview | minor 65535 | Run only when preview is enabled and tool supports it. |
| Plugin transform | Production JVM runtime | Real compiler/agent corpus | Does not corrupt frames, attrs, condy, or symbols. |
| Negative/fuzz | Isolated environment with budget | Malformed input | Controlled rejection, no hangs/OOM. |

With this lesson's JUnit suite, `mvn test` on JDK 11 can verify **parsing major 71** with ASM without executing that fixture. When adding a JDK 27 job, write the fixture 71 loading test on **JDK 27**; never insert `if (currentJdk<27) return;` and report the entire test as having run. When skipping intentionally, use JUnit `Assumptions.assumeTrue(Runtime.version().feature() >= 27)` or a dedicated job with an explicit `SKIPPED` report.

**At minimum, reports should record:** tested JDK vendor/version, ASM version, input major/minor, parser outcome, rewrite outcome, verifier outcome, load/execute outcome, and links to sanitized fixtures/stacktraces. If the tool processes many class files, record file counts per phase without logging sensitive raw bytecode.

## 16. Testing Runtime 27 Must Be a Separate Job

On a JDK 27 JVM, you can define a **trusted test-generated** major 71 fixture and call static method `number()` returning 7. This must run **only after** confirming the runtime is JDK 27 or higher matching the class target. Illustrative sketch for a dedicated test:

~~~java
if (Runtime.version().feature() < 27) {
    throw new IllegalStateException(
        "This execution test requires JDK 27");
}

byte[] bytes = CondyCompatibilityDemo.makeCurrentVersionFixture();
ClassLoader isolated = new ClassLoader(
    CondyCompatibilityDemo.class.getClassLoader()) {
    // A defineClass helper must be provided by the test loader.
};
// Use the ClassLoader.defineClass helper in your test class,
// then reflectively invoke ModernClassFileFixture.number() and assert 7.
~~~

**This is an outline, not a standalone program.** Its purpose is to show the environment precondition and assertion needed; **never** invoke `ClassLoader.defineClass` directly from outside a subclass. When building this test, implement a `FixtureLoader` with a method defining `ModernClassFileFixture` similar to Section 7, and run it only on JDK 27.

**Never** use header tricks to try forcing JVM 24 to run major 71. It must throw `UnsupportedClassVersionError`, which is the correct behavior.

## 17. Reading Real Classes with Auxiliary Tools

`javap -v` on a sufficiently new JDK shows version, constant pool, `BootstrapMethods`, and bytecode:

~~~bash
javap -v -p -classpath target/classes YourClass
~~~

For dynamic fixtures generated **in memory** (like the demo's `CondyFixture`), you can temporarily save it into a test directory to inspect with `javap`:

~~~java
java.nio.file.Files.write(
    java.nio.file.Paths.get("CondyFixture.class"),
    CondyCompatibilityDemo.makeCondy());
~~~

This is an **illustrative snippet**; place it only in tests granted file-write permission, never in production code dumping bytecode into working directories. Signs to check in `javap -v`:

~~~text
major version: 55
Constant pool: ... Dynamic ... #bootstrap_index ... ticket:Ljava/lang/String;
BootstrapMethods: ... CondyCompatibilityDemo.bootstrap ...
Code: ldc ...; areturn
~~~

Line formatting and constant indices are chosen by `javap`; avoid asserting exact index numbers unnecessarily. If you run an older `javap` on a newer class version, the tool may not understand all features. Use **the JDK matching the target class** for deep inspection rather than relying solely on an outdated `javap`.

### 17.1. Telemetry to Capture When Tools Fail

- Major/minor and runtime Java feature version.
- Effective ASM / Byte Buddy / agent plugin version, not just declared dependencies.
- Sanitized class name, source artifact, SHA-256, and build tool/compilation flags.
- Failing phase: parser, writer, verifier, `defineClass`, bootstrap resolution, execution.
- **Non-sensitive** field descriptor, bootstrap handle owner/name, and error category.
- On `BootstrapMethodError`, cause chain in controlled internal logs.

Avoid logging full production class bytes if they might contain literals/tokens, keys, internal details, or sensitive source.

## 18. Security When Receiving Untrusted Bytecode

A class file is **externally supplied binary input** if your library scans plugins, uploaded JARs, or untrusted dependencies. Reading classes with a parser can expose bugs around resource exhaustion, invalid lengths, recursion, or memory allocation. **Loading/executing classes is a far greater risk**: Java provides no reliable general-purpose security sandbox merely because you create another `ClassLoader`.

Recommendations:

1. Enforce **limits on file/JAR size, entry count, total uncompressed bytes, and time** before parsing; defend against ZIP bombs.
2. Use a **patched ASM release** and monitor advisories/release notes. ASM 9.11 includes hardening for `BootstrapMethods` length, code length, recursion, and `ConstantDynamic`; 9.11.1 fixed a regression and frame-computation limits.
3. Bound **depth and volume** when traversing nested dynamic constants, annotations, signatures, and attributes.
4. Never let `ClassWriter.COMPUTE_FRAMES` analyses arbitrarily load classes from untrusted artifacts into a service JVM.
5. Run fuzz/malformed tests in an **isolated process/container** with CPU/memory/time quotas; kill processes exceeding limits.
6. **Never `defineClass`/invoke methods from untrusted classes** inside a production process merely to "check compatibility".
7. Record safe telemetry; do not create high-cardinality metrics from every internal class name.
8. Protect repository/toolchain supply chains; pin dependencies and verify signatures/checksums per policy.
9. For preview or unknown-attribute inputs, choose **explicit failure** rather than stripping information and returning an apparently successful output.
10. Verify test assets and parsers on real JDKs/OSes rather than extrapolating from a single development environment.

The demo example **only executes bytecode generated by the test itself**. This is an intentional safety decision, not an accidental limitation of ASM.

## 19. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Testing only `ClassReader` constructor | Misses bugs in `accept`/visitor/write. | Parse + visitor + roundtrip + verifier/execute at right levels. |
| Seeing `invokedynamic` and calling it condy | Tag 18 differs from tag 17. | Check `ConstantDynamic` in `visitLdcInsn`. |
| Emitting condy in major 52/54 | Violates valid class-file version. | Choose major 55+ and test on matching JVM. |
| Using old ASM on major 71 classes | Throws unsupported version. | Upgrade ASM/toolchain per release notes and CI. |
| Selecting `Opcodes.V27` and expecting JVM 11 to run it | JVM 11 does not support major 71. | Separate parse/rewrite from execute; dedicated JDK 27 job. |
| Changing two version bytes to 55 to run | Does not backport semantics. | Use a compiler/generator genuinely targeting 11. |
| Assuming every `ldc` is `String`/`Integer` | Overlooks `ConstantDynamic`. | Check type and bootstrap metadata. |
| Dropping `BootstrapMethods` when rewriting | Condy fails to resolve/link. | Preserve attr/handles/args and test execution. |
| Wrong condy field descriptor | Type mismatch or verify/link error. | Validate descriptor per JVMS. |
| Comparing only round-trip bytes | CP ordering can change while semantics stay valid. | Assert semantic invariants + execute. |
| Comparing only class name/version | Can lose condy or corrupt method bodies. | Assert metadata, frames, bootstrap/result. |
| `SKIP_FRAMES` in a transformer | Can produce `VerifyError`. | Preserve/recompute frames accurately. |
| `COMPUTE_FRAMES` loading classes unexpectedly | Classpath failures or execution risk. | Controlled loader & isolated transforms. |
| Swallowing `BootstrapMethodError` | Hides runtime resolution failures. | Preserve cause/phase and fail tests. |
| Testing Java 27 class on JVM 24 and calling it a parser bug | JVM 24 cannot run major 71. | Test parser separately; execute on JDK 27. |
| Disabling preview skip without checking minor | Tests run on wrong release or fail mysteriously. | Preview only on matching JDK with `--enable-preview`. |
| Up-to-date ASM core yet plugin shades old ASM | Effective dependency still broken. | Inspect dependency tree and shaded modules. |
| Parsing unknown classes without length/recursion limits | OOM/CPU DoS. | Limits + sandbox + patched library version. |
| Treating JUnit on JDK 24 as proving JVM 11 | Proves only source target 11 and runtime 24. | Run a real JDK 11 matrix job. |

## 20. Practice Exercises

**Exercise 1 — reading headers:** Compile a class with `javac --release 11`, read its first 8 bytes. Confirm `CAFEBABE`, major `55`, and expected minor. Why does reading the header not prove valid bytecode?

**Exercise 2 — distinguishing tags:** In `CondyCompatibilityDemo`, point out where `ConstantDynamic` creates tag 17. Contrast with `visitInvokeDynamicInsn` for tag 18. Why cannot one callback replace the other?

**Exercise 3 — version matrix:** Run the test suite on JDK 11, JDK 17, and JDK 27 (when available). Explain why parsing class 71 can PASS on JDK 11 while execution must move to JDK 27.

**Exercise 4 — round-trip:** Rename the condy to `configuration` and have the bootstrap return `"value:configuration"`. Write assertions independent of constant-pool order that still verify the exact result and bootstrap metadata.

**Exercise 5 — nested condy:** Make the static bootstrap argument another `ConstantDynamic`. Write a visitor counting nested dynamic constants with a **depth limit** and detecting cycles or dangerous input.

**Exercise 6 — bootstrap error:** Change the bootstrap to throw a checked exception. Verify the class loads yet errors when `ldc` resolves; record `BootstrapMethodError` and its cause per the JVM contract.

**Exercise 7 — current class file:** Compile a simple class with real JDK 27, read major 71, feed it into ASM 9.11.1, and round-trip it. Compare against `makeCurrentVersionFixture()` which only builds a simple header/method.

**Exercise 8 — preview:** Prepare a `minor 65535` class for a matching JDK release and test the matrix. Why does enabling `--enable-preview` on another JDK not permit an older preview class to run?

**Exercise 9 — frames:** Use ASM to insert a branch into a method with multiple branches. Run `CheckClassAdapter` and the JVM verifier. Explain why recomputing frames may be needed instead of only increasing `maxStack`.

**Exercise 10 — dependency conflict:** Create a project with two libraries pulling in different ASM versions. Use `mvn dependency:tree` to locate the effective version and inspect shaded ASM tools/plugins.

**Exercise 11 — malformed input:** Create a class fixture truncated mid-`constant_pool` or with invalid length. Test the parser with quotas so it fails without hanging. Never execute with `defineClass` when untrusted.

**Exercise 12 — meaning of PASS:** Design separate result reporting for PARSE, ROUNDTRIP, VERIFY, EXECUTE, and BOOTSTRAP. If parser 71 passes while JVM 11 does not support major 71, what statuses are accurate?

**Exercise 13 — corpus:** Assemble a list of classfiles from `javac` 11/17/21/27, another ASM library, and a real agent. Record SHA-256/major/minor/expected traits per fixture so CI can reproduce them.

**Exercise 14 — hardening:** Read the ASM 9.11/9.11.1 release notes; identify changes around recursion, `BootstrapMethods`, and frame limits, and design budgeted regression tests for untrusted input.

## 21. Bytecode Library Testing Completion Checklist

- [ ] Correct **Java 11 target** for source/tool if the application requires JVM 11.
- [ ] Understand tag **17** = `CONSTANT_Dynamic`; tag **18** = `CONSTANT_InvokeDynamic`.
- [ ] Condy appears only in class files **major 55 or higher**.
- [ ] Read `major/minor` accurately; never downgrade versions to run.
- [ ] Current class files verified against the **latest JVM spec**, not guessed from JDK marketing names.
- [ ] ASM/module versions sufficiently recent and aligned, including plugins/agents/shaded dependencies.
- [ ] Tests cover `ConstantDynamic`, bootstrap handle, args, descriptor, and `ldc`.
- [ ] Round-trip tests based on **semantic invariants**, not just byte equality.
- [ ] Verifier and execution tests run on **matching-major JVMs**, strictly with trusted fixtures.
- [ ] Tests cover `BootstrapMethodError`, malformed inputs, unsupported/preview versions, and negative inputs.
- [ ] Corpus includes outputs from other compilers/tools, not solely data generated by ASM itself.
- [ ] Instrumentation preserves/recomputes frames, attributes, and `BootstrapMethods` accurately.
- [ ] Untrusted-input parser enforces byte/time/depth/memory limits and runs in an isolated environment.
- [ ] CI runs dedicated Java 11 runtime and dedicated JDK 27 runtime jobs if the product requires executing class 71.
- [ ] Telemetry separates PARSE/ROUNDTRIP/VERIFY/EXECUTION/BOOTSTRAP and never reports fake passes on skips.
- [ ] Target 11 example tests compiled/run and JUnit assertions verified.

## 22. Official References and Key Takeaways

1. [JEP 309 — Dynamic Class-File Constants](https://openjdk.org/jeps/309): Java 11 adds `CONSTANT_Dynamic`.
2. [JVM Specification Java SE 11 — Chapter 4, class file format](https://docs.oracle.com/javase/specs/jvms/se11/html/jvms-4.html): major 55, constant pool, bootstrap metadata, and format.
3. [JVM Specification Java SE 27 — Chapter 1](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-1.html): releases/major versions up to Java 27 (71).
4. [JVM Specification Java SE 27 — Chapter 4](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-4.html): `CONSTANT_Dynamic`, `BootstrapMethods`, major/minor, and current preview rules.
5. [Java SE 11 — `java.lang.invoke`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/invoke/package-summary.html): bootstrap mechanism, dynamic constants, and resolution timing.
6. [ASM official site](https://asm.ow2.io/): introduction, documentation, how to obtain the library.
7. [ASM official release history](https://asm.ow2.io/versions.html): ASM 9.11.1 October 2026, format support and fixes/hardening.
8. [Maven Central — org.ow2.asm:asm](https://central.sonatype.com/artifact/org.ow2.asm/asm): dependency coordinates and artifact versions.
9. [JUnit Jupiter 5.13.4 release notes](https://docs.junit.org/5.13.4/release-notes/): example test runner used with Maven/Java 11.
10. [Maven Surefire Plugin](https://maven.apache.org/surefire/maven-surefire-plugin/): running unit tests and reporting results automatically.

**Final takeaway:** When testing **bytecode libraries** on **dynamic constants**, you must test `CONSTANT_Dynamic` (tag 17), `BootstrapMethods`, and **resolution during execution**, not merely class headers. A modern ASM parser can read/write class file major **71** on a JVM running Java **11** code, yet **JVM 11 cannot load/execute class 71**. Separate parsing, round-tripping, transforming, verifying, and executing; use test fixtures, a CI matrix, and resource limits to prove compatibility reproducibly.
