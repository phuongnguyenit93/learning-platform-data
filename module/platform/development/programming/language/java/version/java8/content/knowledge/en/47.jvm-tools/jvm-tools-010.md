# Testing Tools, Agents, and Bytecode Libraries on Current JDKs

**Parent topic:** JVM and Tools. **Topic:** Building a systematic testing approach for JVM tools, Java agents, native/JVMTI agents, and libraries that parse, generate, or transform bytecode as the JDK evolves. The focus is on reading new class files, correctness of transformed bytecode, runtime/API compatibility, modules and class loaders, how agents are loaded, and recent JDK changes affecting profilers, coverage, mocking, and diagnostic tools.

**Version baseline:** As of 06-11-2026, **JDK 27** is the current Java SE release, shipped GA on 15-09-2026. JDK 27 uses class-file major version **71**. The Class-File API in package `java.lang.classfile` has been a standard API since JDK 24; JDK 27 uses this API to parse, verify, transform, and generate class files. The agent programs in this article target Java 17+; the Class-File API example requires JDK 24+.

> **Principle:** A bytecode library may run on a new JDK yet still fail to read new class files; a parser able to read class files may still emit bytecode rejected by the verifier; an agent that starts up may still fail during retransformation, module changes, or class loader shifts. You must test **the tool's runtime**, **input class-file version**, **output class-file version**, **agent loading mechanism**, and **post-transform bytecode semantics**.

## 1. Why must JVM tools be tested separately?

Ordinary Java applications primarily use language-level and library-level APIs. Bytecode tools go deeper: reading class-file structures, analyzing the constant pool, method descriptors, stack map frames, exception tables, module attributes, annotations, bootstrap methods, and other JVM structures. A change in the compiler, JVM verifier, module system, or class-file format can break older tools even when application source code has not changed.

Products typically falling into this category:

- **Java agents:** coverage, tracing, profiling, APM, logging, security monitoring, inline mocking, and execution-timing tools.
- **Native/JVMTI agents:** native profilers, debuggers, JVM observation tools, and OS integrations.
- **Bytecode libraries:** ASM, Byte Buddy, Javassist, and the JDK Class-File API.
- **Build/test tooling:** Maven Surefire/Failsafe, Gradle Test, test runners, compiler plugins, code coverage, and test-time instrumentation.
- **JVM diagnostics:** javap, jdeps, jar, jcmd, JFR, jfr, Serviceability Agent, and dump analysis tools.

An instrumentation bug can alter application behavior, cause `VerifyError`, `LinkageError`, `ClassCircularityError`, class loader leaks, or latency spikes. Therefore, tool testing must verify **output bytecode and runtime behavior**, not merely that library APIs were invoked without throwing an exception.

### 1.1. Four compatibility axes to separate

| Axis | Question | Verification example |
| --- | --- | --- |
| JDK running the tool | Can the tool/agent start on the target deployment JDK? | Run the agent and test runner on JDKs in the support policy |
| Input class files | Can the parser read class files emitted by compilers/frameworks? | Java 17 major 61, Java 27 major 71 |
| Output class files | Is transformed bytecode well-formed and accepted by the JVM verifier? | Re-parse, verify, and run with `-Xverify:all` |
| How the agent loads | Does the tool rely on a startup agent or dynamic attach? | Run with `-javaagent`, test dynamic attach, and check JEP 451 |

**Do not use one axis to infer the other three.** For instance, `javac --release 17` only controls the source/API/class files of the compiled program. It does not prove a parser supports Java 27, nor does it prove an agent can retransform running classes on JDK 27.

## 2. Key class-file milestones

A class file begins with magic number `0xCAFEBABE`, followed by minor version and major version. The major version tells the JVM and tools which generation of class-file format the file belongs to.

| Java SE | Class-file major |
| --- | ---: |
| Java 8 | 52 |
| Java 17 | 61 |
| Java 21 | 65 |
| Java 24 | 68 |
| Java 25 | 69 |
| Java 26 | 70 |
| **Java 27** | **71** |

Java SE 27's JVM supports major versions up to 71. If a tool emits a major 72 class file and feeds it to JVM 27, class loading fails because the runtime does not yet support that format. Conversely, a parser running on an older JDK may reject newer class files even though those class files are valid on a newer JDK.

### 2.1. Preview class files have a special minor version

Since Java 12, class files using preview features have minor version `65535`. For example, a Java 27 preview class file has version `71.65535`.

- Preview class files of **the same release** can only be loaded when preview is enabled for that exact release, e.g., `--enable-preview` on JDK 27.
- Preview class files from an older release cannot be loaded merely by enabling preview on a newer release. For example, a `70.65535` class file from Java 26 does not become a valid preview class file on JDK 27.
- Non-preview class files normally have minor version 0 across modern major versions.

When testing a parser or agent, include both regular and preview class-file fixtures. Do not lower the minor version by patching the header and treat that as a valid conversion; class-file contents may depend on preview features and the corresponding release's verifier.

### 2.2. Compiler target and runtime target are two separate choices

`javac --release 17` compiles code with Java 17 APIs and class-file target. Running that class file on JDK 27 is a runtime test. It does not produce a Java 27 fixture.

To build fixtures for multiple releases:
- Use the corresponding compiler release or CI with the corresponding JDK.
- Store class-file fixtures per release for parsers/transformers to test against.
- Record which source, compiler version, and preview flags produced each class file.
- Do not hand-edit major/minor versions to simulate a newer compiler.

If a tool must support class files from multiple releases, fixtures should cover the product's supported baseline, supported LTS releases, and the latest release the tool claims to support.

## 3. JDK 27 changes affecting tooling

JDK 27 does not merely bump the major version to 71. Tools that inspect JVM structures, observe objects, or process diagnostic data must test the following runtime changes.

| Change in JDK 27 | Impact on tools/agents |
| --- | --- |
| Class file major 71 | Parsers, writers, verifiers, and instrumentation libraries must recognize Java 27 class files |
| Compact Object Headers enabled by default on HotSpot | Profilers/native agents must not assume fixed internal object header sizes or offsets |
| G1 becomes the default garbage collector across all HotSpot environments | Test tools collecting GC/JFR metrics with default G1 and other collectors the product supports |
| JFR redaction by default for command-line arguments, initial values of environment variables, and system properties | Recording analysis tools must not assume all sensitive values appear in plaintext |
| Serviceability Agent removes the `clhsdb printmdo` command | Diagnostic scripts relying on this command must be updated |
| `jcmd VM.security_properties` available | Can be used to inspect active security properties in the JVM |

**Compact Object Headers:** Tools should use supported APIs like JVMTI, JFR, and Management APIs rather than reading internal object header offsets with `Unsafe` or assuming HotSpot layouts. If a profiler has layout-dependent native code, run regressions on JDK 27 both with defaults and with compact headers disabled while the runtime still supports that option.

**JFR redaction:** Tests should verify sensitive data is redacted per current configuration. Do not make tests pass by turning off all redaction unless the product has an explicit business requirement. If a tool needs a specific field, design events or redaction configuration with an allowlist and test recording access permissions.

**Serviceability Agent:** If a tool uses `clhsdb`, check supported commands on the target JDK. Do not rely on internal output that has no stability guarantee across releases.

## 4. Java agents and the Instrumentation lifecycle

Java agents use the `java.instrument` module. An agent JAR contains an agent class and a manifest declaring an entry point. The JVM passes an `Instrumentation` object to the agent to register transformers or perform supported instrumentation operations.

There are three common startup mechanisms:

| Mechanism | Manifest | Entry point | Timing |
| --- | --- | --- | --- |
| Startup agent | `Premain-Class` | `premain(String, Instrumentation)` | JVM startup, before application `main` |
| Dynamic agent | `Agent-Class` | `agentmain(String, Instrumentation)` | After JVM is running, if implementation permits attach |
| Agent inside executable JAR | `Launcher-Agent-Class` | `agentmain(String, Instrumentation)` | Before application `main` when launcher supports it |

For startup agents, a typical command is:

~~~bash
java -javaagent:trace-agent.jar=demo/ -jar application.jar
~~~

Multiple `-javaagent` flags can be passed on the same command line. `premain` is invoked in the order agents are declared. This order matters because transformers can process the same class file sequentially.

### 4.1. Agent JAR manifest

Example:

~~~text
Manifest-Version: 1.0
Premain-Class: demo.TraceAgent
Can-Redefine-Classes: true
Can-Retransform-Classes: true

~~~

- `Premain-Class` is the binary name of the class containing `premain`.
- `Can-Redefine-Classes` declares whether the agent needs redefine capability.
- `Can-Retransform-Classes` declares whether the agent needs retransformation capability.
- Undeclared capabilities default to `false`.

Do not enable capabilities “just in case”. Request only what the agent actually uses, then check `Instrumentation.isRedefineClassesSupported()` and `isRetransformClassesSupported()` before calling those APIs.

### 4.2. ClassFileTransformer

`ClassFileTransformer` receives class file bytes before the JVM defines the class. It can be invoked when:
- A class is loaded for the first time.
- A class is redefined.
- A class is retransformed if the transformer is retransformation-capable.

Current signature example:

~~~java
byte[] transform(
        Module module,
        ClassLoader loader,
        String className,
        Class<?> classBeingRedefined,
        ProtectionDomain protectionDomain,
        byte[] classfileBuffer);
~~~

Rules to remember:

1. `className` uses internal form with `/` slashes, such as `demo/Greeter`.
2. `loader` may be `null` for the bootstrap class loader.
3. `classBeingRedefined` is `null` when a class is loaded for the first time.
4. Do not mutate `classfileBuffer` directly; treat it as read-only input.
5. Return `null` if no transformation is needed.
6. If making changes, return a new `byte[]` containing a complete, valid class file.
7. When multiple transformers apply, the output of the preceding transformer is the input to the next.
8. An exception thrown from a transformer does not automatically abort overall class loading; by contract, it has the same effect as not transforming. Therefore, log/record error metrics explicitly rather than expecting an exception to fail tests.

**Be careful with core JDK classes:** If a transformer handles class `C`, yet while transforming it loads or resolves `C` itself or a dependency forming a cycle, `LinkageError` or circularity errors can occur. Transformers should stay small and avoid unnecessary reflection or class loading inside the callback.

### 4.3. Redefine and retransform are not arbitrary schema editors

HotSwap/Instrumentation supports modifying method bodies within JVM limits. Do not assume you can freely add/remove fields, methods, change signatures, superclasses, or class structure when redefining an already-loaded class.

Instrumentation design should:
- Include needed helper fields/methods in the class on initial load if schema rules permit.
- Prefer modifying method bodies whenever possible.
- Check capabilities before redefining/retransforming.
- Test on the exact JVM vendor/version.
- Test multiple retransforms to ensure output stability and no duplicate instrumentation.

Transformers with `canRetransform=false` are not re-invoked in the same way during each retransform; the JVM reuses previous results for the non-retransform-capable group. Transformers with `canRetransform=true` are called again. Test both types if the agent supports retransformation.

## 5. Dynamic attach and JEP 451

Dynamic attach lets a tool connect to a running JVM and request the JVM to load an agent. The commonly used Java API is `com.sun.tools.attach.VirtualMachine` in JDK module `jdk.attach`. This is a JDK API, not a portable Java SE API guaranteed present in every runtime image.

JEP 451 was delivered in JDK 21:
- The JVM warns when a Java agent or JVM TI agent is loaded into a running JVM.
- Startup agents via `-javaagent` or `-agentlib` do not trigger this dynamic-load warning.
- On HotSpot, `-XX:+EnableDynamicAgentLoading` is an explicit opt-in for dynamic loading and can silence the warning.
- `-XX:-EnableDynamicAgentLoading` helps test whether an application/test framework depends on dynamic attach.
- The JEP prepares to disallow dynamic loading by default in a future release. When supporting new JDKs, verify actual status rather than assuming this mechanism will always remain enabled by default.

**Recommendation for test frameworks:** If a mocking, coverage, or profiling library self-attaches an agent to the running JVM, check whether the agent can be loaded at JVM startup via `-javaagent`. This makes test behavior explicit and avoids reliance on the Attach API and dynamic loading warnings.

A runtime image built with `jlink` might omit the `jdk.attach` module. If the product requires the Attach API, verify the module is present in the deployment image. Dynamic attach also depends on OS permissions, process ownership, providers, and target JVM settings. Do not treat attach succeeding on a dev machine as proof it will succeed in a container or production environment.

### 5.1. Java agents vs. native JVMTI agents

Java agents and native JVMTI agents share the goal of observing/transforming the JVM, yet differ in mechanism:

- Java agents use `java.lang.instrument`, class file transformers, and a Java bytecode library.
- Native agents use the JVM Tool Interface (JVMTI), native libraries, and OS/CPU ABIs.
- Native agents are typically loaded via `-agentlib:name` or `-agentpath:/path/to/lib`.
- Dynamic attach can load either Java agents or native agents if the implementation supports it.

For native agents, the test matrix must also include OS, CPU architecture, native compiler/runtime, and ABI. Do not hard-code HotSpot internal layouts or assume compact object headers are always disabled.

## 6. Module system and class loaders in instrumentation

### 6.1. Same class name across different class loaders means two different types

In the JVM, class identity is determined by **binary name and defining class loader**. Two classes sharing the name `com.example.Plugin` defined by two different loaders may not be assignable to each other.

Transformers should consider all of:
- `className`
- `loader`
- `module`
- `protectionDomain`

Do not use a `Map` keyed solely by class name to store state across all class loaders. That easily conflates distinct classes and can retain class loaders beyond the application's lifecycle. Consider `ClassValue`, weak-key maps, or proper lifecycle cleanup.

### 6.2. Bootstrap, platform, and system class loaders

Agent classes are typically loaded by the system class loader and belong to its unnamed module. If an agent needs helper classes in the bootstrap loader, APIs such as `appendToBootstrapClassLoaderSearch` exist, though they should be used only when truly necessary. Helpers added to bootstrap search must depend only on classes visible to the bootstrap loader; do not assume all application libraries are present there.

Some transformer calls may receive `loader == null`. This is not missing data or a bug; it denotes the bootstrap loader.

### 6.3. Module access differs from bytecode transformation

The Java Platform Module System controls readability, exports, and opens. An agent may need:
- `--add-opens` at startup to support reflection on a specific package.
- `Instrumentation.redefineModule(...)` to add reads/exports/opens as permitted by the API.
- `--add-modules` to ensure required modules are resolved into the boot layer.

Opening a package for reflection does not fix verifier, linkage, or missing-class errors. Likewise, transforming bytecode successfully does not automatically grant access to non-exported/non-opened packages. Test classpath, module path, and trimmed runtime images separately.

## 7. Standard Class-File API in the JDK

Since JDK 24, Java includes the standard `java.lang.classfile` API in module `java.base`. This API evolved through preview phases before finalization. It supports:
- Parsing class files into a `ClassModel`.
- Accessing classes, methods, fields, constant pools, and attributes.
- Verifying class files.
- Transforming class files via `ClassTransform`.
- Generating class files via `ClassBuilder`.
- Selecting options affecting parsing, writing, and stack map generation.

A helpful method is `ClassFile.latestMajorVersion()`, which returns the newest major version supported by the current runtime. On JDK 27, this value is 71; on JDK 24, it is 68.

**The Class-File API does not replace the Java agent API.** `ClassFileTransformer` still takes and returns `byte[]`. An agent can use the Class-File API inside its callback to parse and transform bytes. The standard API reduces reliance on third-party parsers if a tool only needs to process class-file structures per the running JDK's API.

### 7.1. When are third-party libraries still needed?

| Tool | Strengths | Suitable when |
| --- | --- | --- |
| Class-File API | Standard JDK API, parse/verify/transform/generate | Wanting fewer dependencies and targeting JDK 24+ |
| ASM | Low-level visitor/tree API, fine-grained bytecode control | Needing complex transforms and supporting many class-file versions |
| Byte Buddy | High-level API for creating types, methods, and agents | Needing instrumentation/Advice or code generation without manipulating every instruction manually |
| Javassist | Bytecode manipulation API with high-level abstractions | Project already uses it and current version supports target class files |

Do not pick a library solely because it compiles on a new JDK. Check the version matrix, changelogs, release notes, and actual tests against the newest class files the product accepts. For parsers/transformers running on older JDKs that must read newer class files, the library's own class-file format support matters more than the Java version used to compile the library.

## 8. Bytecode library versions to check

As of 06-11-2026, notable public milestones include:

| Component | Current published version milestone | Testing significance |
| --- | --- | --- |
| ASM | 9.11.1; ASM 9.11 added `Opcodes.V27` | Use a version supporting Java 27 class files; check 9.11.1 bug fixes |
| Byte Buddy | 1.18.16; 1.18.15 announced Java 28 support | 1.18.16 updates ASM to 9.11.1; test Advice, constructors, frames, and dynamic attach |
| JaCoCo | 0.8.16 officially supports Java 27 | Avoid older versions with only experimental support if production runs JDK 27 |
| JDK Class-File API | Available since JDK 24; JDK 27 accepts major 71 | No external dependency needed for basic class-file operations on JDK 24+ |

This is a **version snapshot as of the writing date**, not a guarantee that version numbers will stay the same. When upgrading the JDK or libraries, check the latest release notes, security fixes, compatibility matrices, and dependency trees.

### 8.1. Inspecting the dependency graph

A project can pull in multiple versions of ASM via Byte Buddy, JaCoCo, mocking frameworks, or build plugins. If `asm`, `asm-tree`, `asm-commons`, and `asm-util` modules drift out of version sync, errors can appear at runtime despite compilation succeeding.

Maven:

~~~bash
mvn dependency:tree -Dincludes=org.ow2.asm,net.bytebuddy,org.jacoco
~~~

Gradle:

~~~bash
./gradlew dependencyInsight --dependency asm --configuration testRuntimeClasspath
./gradlew dependencyInsight --dependency byte-buddy --configuration testRuntimeClasspath
~~~

Inspect dependencies of the test runtime, agent runtime, and build plugins alike. A new version on the compile classpath does not guarantee test workers or the agent JAR use that same version.

## 9. Bytecode constructs that must be in fixtures

A test suite using only a simple class with a constructor and one method will miss many bugs. When a library parses/transforms class files, maintain fixtures containing:

- Classes, interfaces, enums, annotations, and generic signatures.
- `StackMapTable`, exception tables, and line/local-variable tables.
- Runtime visible/invisible annotations and type annotations.
- `invokedynamic`, lambdas, method handles, and bootstrap methods.
- `CONSTANT_Dynamic` (dynamic constants) when supported by the target release.
- Nest hosts/members, inner classes, and synthetic/bridge methods.
- Record components and sealed classes/permitted subclasses.
- `module-info.class`, module attributes, and service metadata.
- Multi-release JARs with base entries and `META-INF/versions/N`.
- Classes compiled from preview features, if the product supports preview.
- Classes generated by frameworks or Kotlin/Scala/Groovy if those languages are in scope.

With ASM, pay attention to `ClassReader`, `ClassWriter`, `ClassVisitor`, `MethodVisitor`, `Frame`, and attribute visitors. If using `ClassWriter.COMPUTE_FRAMES`, test the superclass/common supertype resolver; the test class loader may not see every dependency. Do not merely assert that `ClassWriter.toByteArray()` throws no exception.

## 10. Verifying bytecode before and after transformation

A solid testing pipeline has multiple verification layers:

1. **Parse:** the parser accepts the class file and reads the class name, version, methods, and attributes.
2. **Structural verification:** the Class-File API or library verifier finds no structural errors.
3. **JVM verification:** load/execute the transformed class on the target JVM with `-Xverify:all`.
4. **Behavioral tests:** invoke transformed methods and compare results against expected behavior.
5. **Repeatability:** run the transform twice and verify instrumentation is not duplicated unintentionally.
6. **Retransformation:** check that already-loaded classes can be retransformed per capability and schema rules.
7. **Compatibility:** run the same output across all JDKs in the support matrix.

A transform can produce a byte array valid at the parser level yet still have broken stack map frames or method references. Running `ClassFile.verify` or `CheckClassAdapter` alone is not enough to prove the JVM will load the class successfully. Load/execute output in an actual forked JVM.

### 10.1. Stack map frames and the verifier

In modern class files, stack map frames are a core part of bytecode verification. When inserting instructions, altering control flow, or modifying exception handlers, tools must ensure:
- `max_stack` and `max_locals` are adequate.
- Branch targets and exception handlers are valid.
- Frame state at every basic block is accurate.
- Uninitialized object/constructor states are not corrupted.
- Method descriptors, return types, and operand stack match.
- Bootstrap method/constant pool entries still reference valid targets.

Even seemingly simple linear instruction insertions can break frames at branches or exception handlers. Always run the verifier and behavioral tests after transformation.

### 10.2. Transforms must remain stable when invoked again

An agent can be invoked again during retransformation. If every callback inserts the same logging call again, classes become double-instrumented. Design transforms to:
- Detect whether a class/method already has an appropriate marker or state.
- Never mutate the input byte array.
- Return `null` when no change is needed.
- Handle classes already transformed by another agent.
- Never assume the transformer is the only one or always runs first.
- Test multiple agents in varying orders on the same JVM.

## 11. Java 17+: Example agent observing loaded classes

This example creates a startup agent that registers a `ClassFileTransformer`. The agent only logs class names in the `demo` package and returns `null`, meaning it does not alter bytecode. The goal is to verify the manifest, `premain` entry point, transformer callback, and class loading order.

Directory layout:

~~~text
src-agent/
  demo/
    TraceAgent.java
src-app/
  demo/
    Main.java
    Greeter.java
out/
  MANIFEST.MF
~~~

File **TraceAgent.java**:

~~~java
package demo;

import java.lang.instrument.ClassFileTransformer;
import java.lang.instrument.Instrumentation;
import java.security.ProtectionDomain;

public final class TraceAgent {
    public static void premain(String args, Instrumentation inst) {
        String prefix = args == null || args.isBlank()
                ? "demo/"
                : args;

        inst.addTransformer(new ClassFileTransformer() {
            @Override
            public byte[] transform(
                    Module module,
                    ClassLoader loader,
                    String className,
                    Class<?> classBeingRedefined,
                    ProtectionDomain protectionDomain,
                    byte[] classfileBuffer) {

                if (className != null
                        && className.startsWith(prefix)) {
                    System.out.println("SEEN " + className);
                }

                return null;
            }
        }, false);
    }
}
~~~

File **Main.java**:

~~~java
package demo;

public final class Main {
    public static void main(String[] args) {
        System.out.println(new Greeter().message());
    }
}
~~~

File **Greeter.java**:

~~~java
package demo;

public final class Greeter {
    public String message() {
        return "Hello from instrumented app";
    }
}
~~~

Manifest **MANIFEST.MF**:

~~~text
Manifest-Version: 1.0
Premain-Class: demo.TraceAgent

~~~

Compile and package (Bash commands):

~~~bash
mkdir -p out/agent-classes out/app-classes

javac --release 17 -d out/agent-classes \
  src-agent/demo/TraceAgent.java

jar cfm out/trace-agent.jar out/MANIFEST.MF \
  -C out/agent-classes demo

javac --release 17 -d out/app-classes \
  src-app/demo/Main.java src-app/demo/Greeter.java

java -Xverify:all \
  -javaagent:out/trace-agent.jar=demo/ \
  -cp out/app-classes demo.Main
~~~

**Verified stdout:**

~~~text
SEEN demo/Main
SEEN demo/Greeter
Hello from instrumented app
~~~

Explanation:
- `premain` runs before the application's `main`.
- The agent registers the transformer before the application starts loading `demo/Main`.
- `className` uses `/` slashes, so the `demo/` prefix matches.
- `classfileBuffer` is left untouched; the callback returns `null` to indicate no transformation.
- `-Xverify:all` instructs the JVM to perform full verification when loading classes.
- This agent **only observes**; it does not prove an actual bytecode transformation is correct. When moving to inserting instructions, construct a new byte array, verify it, and run dedicated behavioral tests.

The sample was compiled and run in the workspace on JDK 24.0.2; the output shows the startup agent and callback functioning. Run the same test on JDK 27 in CI as well.

## 12. Java 24+: Using the Class-File API to parse and verify

The following example reads a class file and prints its internal class name, major version, and verifier error count.

Create file **ClassFileApiDemo.java**:

~~~java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.nio.file.Path;

public class ClassFileApiDemo {
    public static void main(String[] args) throws Exception {
        ClassFile classFile = ClassFile.of();
        ClassModel model = classFile.parse(Path.of(args[0]));

        System.out.println("Class: "
                + model.thisClass().asInternalName());
        System.out.println("Major: " + model.majorVersion());
        System.out.println("Verify errors: "
                + classFile.verify(model).size());
        System.out.println("Runtime max major: "
                + ClassFile.latestMajorVersion());
    }
}
~~~

Compile and run on JDK 24+:

~~~bash
javac --release 24 -d out/tools ClassFileApiDemo.java

java -cp out/tools ClassFileApiDemo \
  out/app-classes/demo/Main.class
~~~

Example input `Main.class` compiled with `--release 17`:

**Stdout on JDK 24:**

~~~text
Class: demo/Main
Major: 61
Verify errors: 0
Runtime max major: 68
~~~

On JDK 27, the same major 61 input class still parses; the `Runtime max major` line is expected to be **71**. This API was finalized in JDK 24; the program above cannot compile with `--release 17` because package `java.lang.classfile` did not exist in Java 17.

**Limitation:** `ClassFile.verify` is one verification step for a class file. To prove runtime behavior in the JVM, you still need to run the generated/transformed class on the target runtime, optionally with `-Xverify:all`. The parser can catch malformed/unsupported class files; `ClassModel` accessors may also throw errors during on-demand parsing.

## 13. JDK tools for diagnosing class files and dependencies

Tools bundled with the JDK help diagnose root causes before writing extra debug code.

### 13.1. javap

`javap` disassembles class files. Useful commands:

~~~bash
javap -verbose -classpath out/app-classes demo.Main
javap -c -s -p -classpath out/app-classes demo.Greeter
javap -verify -classpath out/app-classes demo.Main
~~~

- `-verbose`: constant pool, class version, flags, attributes.
- `-c`: bytecode instructions.
- `-s`: descriptors.
- `-p`: also display private members.
- `-verify`: additional verification info.
- `--multi-release 27`: select versioned entries when inspecting multi-release JARs.

**Note:** `javap` does not automatically pick a versioned entry in a multi-release JAR when passed on a regular classpath. Use `--multi-release` or a URL pointing to the specific versioned entry to inspect the right class file.

### 13.2. jdeps

Find dependencies and references to JDK internal APIs:

~~~bash
jdeps --jdk-internals --recursive out/trace-agent.jar
jdeps --multi-release 27 --jdk-internals library.jar
~~~

`jdeps --jdk-internals` helps catch compile-time dependencies on internal APIs. It does not find all dynamically constructed reflective accesses; combine with runtime tests, logs, and dependency checks.

### 13.3. jar

Inspect JAR and module structure:

~~~bash
jar --list --file library.jar
jar --describe-module --file library.jar
~~~

For an agent JAR, verify the actual packaged manifest:

~~~bash
jar --list --file trace-agent.jar
unzip -p trace-agent.jar META-INF/MANIFEST.MF
~~~

Do not inspect only the source manifest file; verify the manifest contents inside the JAR after packaging.

### 13.4. jcmd, JFR, and diagnostics

On a running JVM:

~~~bash
jcmd <pid> help
jcmd <pid> VM.command_line
jcmd <pid> VM.system_properties
jcmd <pid> VM.classloaders
jcmd <pid> VM.security_properties
~~~

Specific commands depend on the JDK/provider. JDK 27 adds `VM.security_properties`, useful when checking effective runtime security properties.

For recordings:

~~~bash
jfr summary recording.jfr
jfr print --events jdk.ExecutionSample recording.jfr
~~~

When testing JFR on JDK 27, remember that command-line/environment/property fields may be redacted by default. Test your parsers/reports with redacted recordings rather than assuming every field is always present.

## 14. Multi-release JARs and versioned class files

A multi-release JAR allows a library to ship different implementations per Java release. The JAR contains in its manifest:

~~~text
Multi-Release: true
~~~

Entries can live at:
- JAR root: baseline implementation.
- `META-INF/versions/17/...`
- `META-INF/versions/21/...`
- `META-INF/versions/25/...`

When a Java 27 runtime loads a multi-release JAR, it chooses the highest versioned entry not exceeding the running release, then falls back to lower entries or root.

Tools transforming JARs must:
- Preserve `META-INF/MANIFEST.MF`.
- Not drop `META-INF/versions/N` entries.
- Process each class file according to its respective version.
- Not place a class file with a major version higher than allowed into a versioned directory.
- Keep public/protected APIs consistent per the multi-release JAR specification.
- Check module descriptors at root and in versioned directories if present.

Use `javap --multi-release 27` and `jdeps --multi-release 27` to inspect the release's exact view. Do not parse only root entries and conclude the whole JAR is Java 27 compatible.

## 15. CI test matrix for agents and bytecode libraries

A practical matrix should separate the JDK running the tool from the class files the tool must process.

| Test group | Data/Runtime | What to confirm |
| --- | --- | --- |
| Baseline runtime | Lowest JDK the product still supports | Agent/tool starts and handles basic classes |
| LTS runtime | LTS JDKs the product commits to support | No module, attach, or verifier failures |
| Current runtime | JDK 27 | Supports class major 71 and new runtime changes |
| Class file fixtures | Major 52, 61, 65, 68, 69, 70, 71 as applicable | Parser recognizes properly, transform does not corrupt |
| Preview fixtures | Minor version 65535 for the exact release | Handled per preview policy |
| Agent startup | `-javaagent`/`-agentlib` | Agent loads before app, manifest valid |
| Dynamic attach | `agentmain`/Attach API | Warnings, permissions, and flags tested |
| Retransformation | Already-loaded classes, multiple retransforms | No duplicate instrumentation, obeys schema rules |
| Modules/class loaders | Classpath, module path, custom loaders | No type identity or access confusion |
| Packaging | Standard JARs and multi-release JARs | No lost versioned entries, manifest, or module info |
| Runtime verification | `-Xverify:all` | No `VerifyError`/`ClassFormatError` |
| Behavioral | Run transformed methods | Results and exceptions match expectations |
| Native agent | OS/CPU support matrix | ABI, native library, and JVMTI compatible |

Example release matrix if a product supports these runtimes: JDK 17, 21, 25, and 27. If the support policy includes other JDKs, add them to the matrix. You do not need to test every JDK ever released; test the committed baseline, key LTS releases, and the current release.

### 15.1. Using `--release` to lock down baseline APIs

If the tool must run on JDK 17 or newer, compile the core agent with:

~~~bash
javac --release 17 -d out/classes src/main/java/demo/*.java
~~~

Code using the Class-File API must be isolated into a module/source set built only on JDK 24+ or backed by an alternative implementation for older JDKs. Do not directly reference `java.lang.classfile` in code compiled with `--release 17`.

### 15.2. Testing dynamic attach as a real dependency

Try running test workers with:

~~~bash
java -XX:-EnableDynamicAgentLoading -jar test-runner.jar
~~~

If a framework attempts to attach an agent to the running JVM, tests may fail or report disallowed access. When that happens:
- Identify which agent is being attached and why.
- Check whether the test runner supports configuring `-javaagent` at startup.
- Pin exact versions of the framework and agent.
- Avoid adding `-XX:+EnableDynamicAgentLoading` everywhere just to suppress warnings.
- Only enable dynamic loading when deployment genuinely requires it and policy permits.

### 15.3. Testing multiple agents

If the test runtime combines JaCoCo, Byte Buddy, Mockito inline, and an internal agent, record the `-javaagent` order. Test separately:
- Each agent individually.
- The combined agent suite in production order.
- Retransformation after multiple transformers have run.
- Classes defined by custom class loaders.
- Forked JVM test runs separately from IDE runners if the product uses both.

Transformer ordering can alter the bytecode input seen by subsequent transformers. Do not take a single passing result in an IDE to mean Maven/Gradle forked tests behave identically.

## 16. JDK 27: Additional tests for profilers and diagnostic agents

Beyond class major 71, add the following tests:

1. **Compact Object Headers:** run profiler/JVMTI agents on JDK 27 defaults; verify no assumptions about internal object header layout.
2. **Default G1:** confirm GC events/metrics are collected properly when no collector flag is passed.
3. **JFR redaction:** test reports with recordings where command-line arguments, environment, and initial system properties are redacted.
4. **Serviceability Agent:** remove dependencies on `clhsdb printmdo`; use supported APIs/commands.
5. **Security properties:** use `jcmd VM.security_properties` when runtime security settings need inspection.
6. **Class-File API:** verify `ClassFile.latestMajorVersion()` is 71 on JDK 27 and parsers handle major 71 class files.
7. **Preview:** test Java 27 preview class files on JDK 27 with `--enable-preview`; do not treat Java 26 preview class files as equivalent fixtures.

If an agent relies on HotSpot internal structures or native access, test on the exact production vendor/architecture. Java SE APIs may stay stable while HotSpot internal implementation details change between releases.

## 17. Quality assurances when writing transformers

A good transformer adheres to these principles:

- **Fast:** callbacks can run on class loading paths; avoid network I/O, long locks, or full classpath scans.
- **Do not re-enter the class being transformed:** avoid loading dependencies that cause class circularity.
- **Filtered:** scope down packages/classes to handle, avoiding unnecessary instrumentation of JDK and framework classes.
- **Do not mutate input:** always produce new output bytes when making changes.
- **Controlled error handling:** log concisely; do not let a parser error hide a transformation failure.
- **Idempotent:** retransforming does not insert duplicate instrumentation.
- **Loader-aware:** do not store state keyed solely by class name.
- **Module-aware:** distinguish module readability from bytecode validity.
- **No illegal schema edits:** respect redefine/retransform restrictions.
- **Kill switch:** provide a way to disable an instrumentation group if production issues occur.

When using ASM, `ClassWriter.COMPUTE_FRAMES` may need to resolve hierarchy to compute common superclasses. With custom class loaders or dependencies absent from the tool classpath, resolution can fail or produce wrong results. Override the resolver appropriately or use the Class-File API/a strategy suited to that environment.

## 18. Agent security and reliability

Agents execute inside the application process and have the power to alter bytecode. An untrusted agent can:
- Alter authentication or authorization logic.
- Read sensitive data.
- Inject network calls or exfiltrate data.
- Corrupt class files and cause crashes.
- Interfere with other profilers/monitoring.

Therefore:
- Only load agents from verified sources.
- Pin versions, checksums, and artifact signatures.
- Track transitive dependencies and apply security fixes.
- Do not let external clients arbitrarily specify agent paths.
- Restrict agent file/network access per deployment policy.
- Test malformed class files, unusually large files, nested attributes, and untrusted inputs.
- Do not leave verbose debug logging containing sensitive production data enabled outside diagnostics.

Tools parsing class files from plugins, build artifacts, or users must also protect against malformed inputs and resource exhaustion. Keeping parser libraries updated and bounding processing size/depth are part of security testing.

## 19. Common errors and root-cause triage

| Symptom | Common cause | How to check |
| --- | --- | --- |
| `UnsupportedClassVersionError` | Runtime does not support class major/minor | `javap -verbose`, check JDK target |
| Parser reports unsupported class version | Bytecode library too old | Check release notes/version matrix |
| `VerifyError` | Broken stack map frame, operand stack, or type flow | `-Xverify:all`, `javap -c -v`, verifier API |
| `ClassFormatError` | Malformed output class file | Re-parse output, inspect constant pool/attributes |
| `NoClassDefFoundError` | Agent helper not visible to target class loader | Check loader, bootstrap search, module graph |
| `ClassCastException` despite identical class names | Two different defining class loaders | Log class loader and module of both classes |
| `IllegalAccessError`/`InaccessibleObjectException` | Module/package not exported/opened | Check module graph and reflection privileges |
| Transformer not called again | `canRetransform` false or capability unsupported | Manifest and `isRetransformClassesSupported()` |
| `UnsupportedOperationException` on retransform | Capability not enabled/unsupported | Manifest, provider, and instrumentation flags |
| Dynamic agent loading warning | Test/framework attaching after startup | Find agent JAR and move to `-javaagent` if appropriate |
| Agent cannot attach in runtime image | Missing `jdk.attach` module, provider, or OS permission | Check image modules and process permissions |
| `ClassCircularityError`/`LinkageError` | Transformer loads class being transformed or cyclic dependency | Reduce logic in callback, inspect loaders |
| Duplicate instrumentation inserted | Transformer not idempotent | Test multiple retransforms |
| Fails only on JDK 27 | Class major 71 or new runtime change | Run JDK 27 fixtures, check release notes |
| Fails only inside multi-release JAR | Tool processes only root entries | `javap --multi-release`, check `META-INF/versions` |
| JFR missing command line/environment | JDK 27 default redaction | Check redaction policy and event schema |
| Profiler reports wrong object size | Relies on old HotSpot object layout | Test compact object headers, use supported APIs |
| Fails only in Gradle/Maven tests | Forked JVM differs in agent/dependency order | Print test JVM args and dependency tree |

## 20. Checklist for reviewing a bytecode library or agent

- [ ] Identified baseline JDK and current supported JDK?
- [ ] Confirmed input and output class-file major/minor versions?
- [ ] Have tests for Java 27 major 71 class files?
- [ ] Have tests for preview class files per exact release?
- [ ] Does the parser/writer library's version matrix cover target class files?
- [ ] Checked release notes and security fixes for ASM/Byte Buddy/Javassist/JaCoCo?
- [ ] Are all ASM modules at the same version?
- [ ] Checked dependency trees for both compile and test runtime?
- [ ] Does the agent have a valid manifest and entry point?
- [ ] Does the startup agent run via `-javaagent`?
- [ ] Detected dynamic attach using `-XX:-EnableDynamicAgentLoading` tests?
- [ ] Does the transformer leave input bytes unmutated?
- [ ] Does the transformer return `null` when making no changes?
- [ ] Does the transformer handle exceptions/logging clearly?
- [ ] Tested multiple transformers registered together?
- [ ] Tested redefine/retransform and schema restrictions?
- [ ] Tested custom class loaders, bootstrap loader, and module path?
- [ ] Tested multi-release JARs?
- [ ] Checked with `javap`, `jdeps --jdk-internals`, `jar --describe-module`?
- [ ] Re-parsed/re-verified output class files?
- [ ] Loaded output class files with `-Xverify:all`?
- [ ] Have behavioral tests after transformation?
- [ ] Tested JDK 27 compact object headers, G1, and JFR redaction if relevant to the tool?
- [ ] No reliance on removed diagnostic commands or HotSpot internals?
- [ ] Verified agent artifact provenance and version?
- [ ] Does CI record JDK vendor/version, JVM flags, and agent order?

## 21. Hands-on test pipeline

A small pipeline can be structured as follows:

~~~text
Source / test fixture
       |
       v
Compile on each supported release
       |
       v
Inspect class version and dependencies
       |
       v
Parse with bytecode library / Class-File API
       |
       v
Transform through agent or build-time tool
       |
       v
Parse and verify transformed bytes
       |
       v
Run on target JDK with -Xverify:all
       |
       v
Behavioral + retransformation + module/loader tests
       |
       v
Record JDK, library versions, JVM flags and results
~~~

A good CI pipeline should record:
- JDK vendor, full version string, and architecture.
- Compiler release and preview flags.
- Versions of ASM/Byte Buddy/Javassist/JaCoCo.
- Agent startup arguments and agent order.
- Class-file major/minor versions of fixtures and outputs.
- Verifier results, test results, and JFR/diagnostic artifacts on failure.

Do not rely on a single green build. When upgrading the JDK or a bytecode library, rerun both old and new fixtures to catch backward compatibility regressions as well as new class-file support.

## 22. Review questions

1. Why are the tool's runtime JDK and input class-file version two separate compatibility axes?
2. Which class-file major version does JDK 27 use?
3. What does minor version 65535 signify in modern class files?
4. Why can't a Java 26 preview class file be loaded on JDK 27 merely with `--enable-preview`?
5. Which JDK finalized the standard Class-File API?
6. What does `ClassFile.latestMajorVersion()` return?
7. What must `ClassFileTransformer` do with `classfileBuffer`?
8. When should a transformer return `null`?
9. How do `premain` and `agentmain` differ in startup timing?
10. How does `-javaagent` differ from dynamic attach?
11. What did JEP 451 change for dynamic agent loading?
12. Why should test suites be tested with `-XX:-EnableDynamicAgentLoading`?
13. What role does `Can-Retransform-Classes` play in an agent manifest?
14. Why must idempotence be tested across multiple retransformations?
15. Why can two classes with the same binary class name under different class loaders be two distinct types?
16. Does opening a module replace the bytecode verifier?
17. Why is `javap -verbose` useful when investigating `UnsupportedClassVersionError`?
18. What kind of dependency does `jdeps --jdk-internals` detect?
19. In which directory do multi-release JARs store release-specific class files?
20. Why must output class files be run on a real JVM after parser verification?
21. Which profilers can be affected by default Compact Object Headers in JDK 27?
22. Which tests need to account for JFR redaction in JDK 27?
23. Why shouldn't you use only Java 17 class files to test a tool claiming JDK 27 support?
24. When should the Class-File API be preferred over ASM/Byte Buddy?
25. When do native/JVMTI agents require an OS/CPU architecture test matrix?

**Answer hints:** (1) Runtime APIs and parser input formats may have different support scopes. (2) 71. (3) Class file uses preview features. (4) Preview class files are tied to a specific release. (5) JDK 24. (6) Highest major version supported by the runtime. (7) Treat input as read-only, do not mutate. (8) When not transforming. (9) `premain` before application `main`; `agentmain` after startup or via `Launcher-Agent-Class`. (10) Startup agents load via JVM options; dynamic attach connects to a running JVM. (11) Warns on dynamic loading and prepares for default denial in the future. (12) To detect hidden reliance on dynamic attach. (13) Declares retransformation capability. (14) Avoids duplicate instrumentation insertion. (15) Class identity includes binary name and defining loader. (16) No. (17) Displays class version and bytecode. (18) Static references to JDK internal APIs. (19) `META-INF/versions/N`. (20) Runtime verifier/linker can catch errors parsers miss. (21) Profilers reading internal object layouts. (22) Tests checking events/reports when arguments and environment are redacted. (23) They lack major 71 class files and new structures. (24) When targeting JDK 24+ and wanting a standard API. (25) Because native agents depend on ABI, OS, and architecture.

**Conclusion:** Testing JVM tools on current JDKs requires simultaneously testing class-file formats, the verifier, transformer lifecycles, agent loading, modules/class loaders, multi-release packaging, and runtime changes. JDK 27 raises class-file major version to 71 and introduces changes directly relevant to tooling such as compact object headers, default G1, JFR redaction, and Serviceability Agent changes. Use the standard Class-File API from JDK 24 when appropriate; with ASM, Byte Buddy, Javassist, and JaCoCo, choose versions supporting the target release and test on the exact production runtime. Only declare a tool compatible once transformed class files pass JVM verification, behave correctly, and clear the published CI matrix.

## Current references

- **JDK 27 Release Notes** — runtime changes, JFR, G1, Compact Object Headers, and Serviceability Agent: https://www.oracle.com/java/technologies/javase/27-relnote-issues.html
- **Java SE 27 API Specification**: https://docs.oracle.com/en/java/javase/27/docs/api/
- **Java SE 27 JVM Specification, Class File Format** — major/minor versions, preview class files, and verifier: https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-4.html
- **ClassFile API, Java SE 27** — parse, verify, transform, generate, and latestMajorVersion: https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html
- **Class-File API (JEP 484)** — standard API since JDK 24: https://openjdk.org/jeps/484
- **java.lang.instrument, Java SE 27** — startup/dynamic agents, manifest, and instrumentation: https://docs.oracle.com/en/java/javase/27/docs/api/java.instrument/java/lang/instrument/package-summary.html
- **ClassFileTransformer, Java SE 27** — transform contract, transformer ordering, and retransform behavior: https://docs.oracle.com/en/java/javase/27/docs/api/java.instrument/java/lang/instrument/ClassFileTransformer.html
- **Attach API, Java SE 27** — `jdk.attach` and `VirtualMachine`: https://docs.oracle.com/en/java/javase/27/docs/api/jdk.attach/com/sun/tools/attach/VirtualMachine.html
- **JEP 451** — Prepare to Disallow the Dynamic Loading of Agents: https://openjdk.org/jeps/451
- **JEP 484** — Class-File API: https://openjdk.org/jeps/484
- **JDK 27 javap command**: https://docs.oracle.com/en/java/javase/27/docs/specs/man/javap.html
- **JDK 27 jdeps command**: https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeps.html
- **JAR File Specification** — multi-release JARs and `META-INF/versions`: https://docs.oracle.com/en/java/javase/27/docs/specs/jar/jar.html
- **ASM Versions** — release notes and class-file support: https://asm.ow2.io/versions.html
- **Byte Buddy Release Notes** — version compatibility and ASM integration: https://github.com/raphw/byte-buddy/blob/master/release-notes.md
- **JaCoCo Change History** — Java 27 support: https://www.jacoco.org/jacoco/trunk/doc/changes.html
