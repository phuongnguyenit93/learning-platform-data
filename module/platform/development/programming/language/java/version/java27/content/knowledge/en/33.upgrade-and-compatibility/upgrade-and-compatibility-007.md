# Verifying Bytecode-Reading Libraries, Agents, and Instrumentation Tools

When upgrading an application to **Java 27**, it is not only Java source code and the JVM that must be compatible. Many libraries also **read, generate, inspect, or transform bytecode** during builds, unit tests, proxy generation, mocking, coverage measurement, or telemetry collection. An outdated parser can reject **`.class`** files that a Java 27 JVM loads normally. Conversely, an agent might parse the class file yet emit invalid bytecode, conflict with another agent, or hit module boundaries.

This topic belongs to the **Java 27 Upgrade and Compatibility** chapter of the **Java 27 and Related Knowledge** module. This lesson focuses on APIs and mechanisms **still applicable in Java 27**, without relying on workarounds from older Java releases.

After this lesson, you will be able to identify class-file versions, audit **ASM, Byte Buddy, JaCoCo, PIT, and Mockito**, detect **shaded dependencies**, understand **`premain`/`agentmain`** Java agents, distinguish **`transform`/`retransform`/`redefine`**, use the standard **Class-File API**, and build a repeatable upgrade test matrix.

## 1. Why Does a JDK Upgrade Break Instrumentation Tools?

A compiled **`.class`** file has a binary format defined by the **Java Virtual Machine Specification (JVMS)**. Bytecode parsers must understand:

- Class-file major/minor versions and the constant pool.
- Access flags, fields, methods, and attributes.
- Stack map frames and verification rules.
- New structures that compilers can emit.
- Attributes generated or preserved by compilers and frameworks.

With **Java SE 27**, the standard class-file major version is **71**. A library supporting only up to Java 21 (major 65) can fail when reading new class files, even though a Java 27 JVM runs them without issue.

~~~mermaid
flowchart TD
    A["javac 27 produces class file"]
    B["major version 71"]
    C{"Bytecode-reading component"}
    D["Java 27 JVM"]
    E["ASM / Byte Buddy / build plugin"]
    F["JaCoCo / Mockito / APM agent"]
    G{"Supports JVM 27 format and rules?"}
    H["Reads and processes successfully"]
    I["Version, format, frame, or transform error"]
    A --> B --> C
    C --> D --> G
    C --> E --> G
    C --> F --> G
    G -->|Yes| H
    G -->|No| I
~~~

An upgrade failure can surface **before `main()` starts**, during **compile/test**, or only when a framework generates classes dynamically at runtime. Therefore, every stage must be checked.

## 2. Five Distinct Compatibility Layers

| Layer | What to Verify | Incompatibility Symptoms |
|---|---|---|
| **JVM/runtime** | Can the Java runtime load class files and modules? | `UnsupportedClassVersionError` |
| **Compiler/build** | Do `javac`, Gradle/Maven, and compiler plugins support the JDK/target? | Compile/build errors |
| **Bytecode reader/writer** | Do ASM, Byte Buddy, and enhancers understand class file 71? | `Unsupported class file major version 71` |
| **Agent/instrumentation** | Do agents install and emit valid transformed bytecode? | `ClassFormatError`, `VerifyError`, agent startup failure |
| **Access/integrity** | Do JPMS, attach policies, and module access permit it? | `InaccessibleObjectException`, attach warnings |

**Binary compatibility does not imply functional correctness.** An agent may start without emitting spans, a coverage agent may produce an empty report, or a mocking engine may fail solely on `final` classes.

Distinguish **successful startup** from **working instrumentation functionality**.

## 3. Java 27 Class-File Version

A **`.class`** file header starts with magic bytes **`0xCAFEBABE`**, followed by **`minor_version`** and **`major_version`**.

| Release | Major version |
|---|---:|
| Java 8 | 52 |
| Java 11 | 55 |
| Java 17 | 61 |
| Java 21 | 65 |
| Java 24 | 68 |
| Java 25 | 69 |
| Java 26 | 70 |
| **Java 27** | **71** |

Example **`Greeting.java`**:

~~~java
public final class Greeting {
    public static String message() {
        return "Hello Java 27";
    }
}
~~~

Compile with JDK 27:

~~~bash
javac --release 27 Greeting.java
~~~

Inspect:

~~~bash
javap -verbose Greeting.class
~~~

Expected lines:

~~~text
minor version: 0
major version: 71
~~~

### 3.1. Runtime Version Differs from Target Version

The command:

~~~bash
javac --release 21 Greeting.java
~~~

uses Java 21 language, APIs, and binary targets, typically producing major version **65**. Yet the **build daemon**, **compiler plugin**, and **test process** may still run on JDK 27 or another JDK.

Never treat **`java -version`** output in a terminal as sole proof that every process in your pipeline runs the same JDK.

### 3.2. Minor Version and Preview Features

On Java 27, regular class files have minor **`0`**. Class file **`71.65535`** indicates reliance on preview features of Java 27 itself and requires a runtime configured to allow preview.

Preview classes from other releases are not binaries that can be arbitrarily loaded on Java 27. Within this lesson's scope, **do not use preview features** to bypass compatibility errors.

### 3.3. Why Not Manually Patch the Major Version?

Changing two header bytes from **71** down to **65** does not remove Java 27 instructions, attributes, or semantics that the bytecode uses. The modified file can be rejected by the verifier or misbehave at runtime.

Always upgrade the **parser/transformer** or compile with the proper **`--release`**, rather than spoofing class-file headers.

## 4. Standard `java.lang.classfile` API in Java 27

Since **Java 24**, the **Class-File API** has been officially part of **`java.lang.classfile`** (module **`java.base`**). It supports reading, building, transforming, and verifying class files without relying on internal JDK packages.

| API | Role |
|---|---|
| **`ClassFile.of()`** | Creates a context to parse/build/transform class files |
| **`ClassFile.parse(Path)`** | Parses a file into a `ClassModel` |
| **`ClassModel.majorVersion()`** | Reads the major version |
| **`ClassModel.minorVersion()`** | Reads the minor version |
| **`ClassModel.thisClass()`** | Class metadata from the constant pool |
| **`ClassModel.fields()/methods()`** | List of fields/methods |
| **`ClassFile.verify(...)`** | Validates and returns `VerifyError` instances |
| **`ClassFile.transformClass(...)`** | Emits new class bytes using a `ClassTransform` |

### 4.1. Standalone `.class` Reader Example

Create **`ClassFileInspector.java`**:

~~~java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.nio.file.Path;

public final class ClassFileInspector {

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            System.err.println(
                "Usage: java ClassFileInspector <class-file>"
            );
            return;
        }

        Path path = Path.of(args[0]);

        ClassFile classFile = ClassFile.of();
        ClassModel model = classFile.parse(path);

        System.out.println(
            "Name: " + model.thisClass().asInternalName()
        );
        System.out.println("Major: " + model.majorVersion());
        System.out.println("Minor: " + model.minorVersion());
        System.out.println("Fields: " + model.fields().size());
        System.out.println("Methods: " + model.methods().size());

        var errors = classFile.verify(model);

        System.out.println(
            "Verification issues: " + errors.size()
        );

        for (var error : errors) {
            System.out.println(error);
        }
    }
}
~~~

Run with JDK 27:

~~~bash
javac ClassFileInspector.java
java ClassFileInspector Greeting.class
~~~

For `Greeting.class` compiled with **`--release 27`**, the expected major version is **71**.

**`ClassFile.parse`** may decode elements lazily on demand: a malformed file can fail while traversing deeper into the model. **`ClassFile.verify`** checks class-file structure; it does not prove dependencies exist, class loading succeeds, or business logic is correct.

### 4.2. Does the Class-File API Completely Replace ASM?

Not necessarily. The Class-File API is an excellent choice for new tools **running solely on JDK 24+**. However, if a library must support **Java 17/21**, it cannot call this API directly on runtimes lacking that package.

Multi-target frameworks may still rely on ASM/Byte Buddy or multi-release mechanisms. Choose tools based on **minimum JDK, transformation capabilities, maintainability, and support matrices**.

## 5. Identifying Bytecode-Dependent Tools

| Tool Group | Examples | Why Check? |
|---|---|---|
| Bytecode parser/writer | **ASM** | Parse/generate classes, stack map frames |
| Runtime code generation | **Byte Buddy** | Proxies, advice, agents, dynamic classes |
| Coverage | **JaCoCo** | Instruments classes to measure test coverage |
| Mocking | **Mockito** and backends | Inline mocks, `final` classes/records |
| Mutation testing | **PIT** | Mutates bytecode and runs tests |
| ORM/DI/framework | Proxies/enhancers/weavers | Generates or modifies classes at runtime |
| APM/tracing | Vendor Java agents | Instruments HTTP, DB, frameworks |
| Static analysis | Bytecode scanners | Reads constant pools and class metadata |
| Build-time enhancer | Maven/Gradle plugins | Modifies classes prior to packaging |
| Security scanner | Class analyzers | Scans every class across dependencies |

Errors can appear only on uncommon paths — for instance, solely when mocking a `final` record, ORM lazy-loading an entity, or an APM instrumenting a JDBC driver.

## 6. Checking Bytecode Library Versions

At the time of writing Java 27 documentation (late 2026), published release records indicate:

- **ASM 9.11.1** was released in **October 2026**.
- **JaCoCo 0.8.16** (10/2026) announced **official Java 27 support** and builds on **ASM 9.11.1**.
- **Byte Buddy 1.18.x** received updates throughout 2026, with **1.18.16** updating ASM to 9.11.1; November 2026 release notes record **1.18.17**.

**Version milestones are not blanket guarantees for every framework.** Libraries may embed older ASM versions, use custom classloading, or encounter module restrictions.

Always record the **actually resolved** version, not merely the version desired in configuration files.

### 6.1. Non-Obvious Dependency Example

~~~text
application
 +-- framework A
 |    +-- embedded older bytecode parser
 +-- mocking runtime
 |    +-- Byte Buddy
 +-- testing
 |    +-- JaCoCo
 +-- APM agent (standalone JAR)
      +-- shaded/relocated ASM
~~~

Upgrading ASM in the root project **does not upgrade** ASM embedded inside a standalone agent.

### 6.2. Three-Step Compatibility Verification

1. **Read official compatibility/release notes** for the component.
2. **Confirm the loaded artifact/version** in build, test, and runtime.
3. **Run a canary** that reads, transforms, mocks, and instruments real class-file version 71 bytecode.

Without step three, a version advertised as compatible can still collide with your technology stack.

## 7. Checking Dependencies in Maven

Inspect the dependency tree:

~~~bash
mvn dependency:tree
~~~

Filter relevant components:

~~~bash
mvn dependency:tree -Dincludes=org.ow2.asm:*,net.bytebuddy:*
~~~

Depending on your shell, `*` and `:` may require quoting. Distinguish among:

- **Project dependencies** running in the application.
- **Test dependencies** running in the forked test JVM.
- **Maven plugin dependencies**, which use separate classloaders and do not necessarily appear in the same dependency tree.

When an error happens inside a build plugin, inspect **that plugin's own version** and bundled dependencies, not just runtime libraries.

## 8. Checking Dependencies in Gradle

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

For tests:

~~~bash
./gradlew dependencies --configuration testRuntimeClasspath
~~~

Inspect why a specific Byte Buddy version was chosen:

~~~bash
./gradlew dependencyInsight --dependency byte-buddy --configuration testRuntimeClasspath
~~~

In Windows PowerShell, run **`gradlew.bat`** and place arguments on a single line if needed.

**Gradle daemon Java**, **compiler toolchain Java**, and **test JVM Java** are not always identical. Record all three when reproducing failures.

The Gradle/plugin version running the daemon must also support JDK 27; having a compiler toolchain accept 27 does not prove build plugins use a compatible ASM version.

## 9. Shading and Relocated Libraries

A Java agent may bundle:

~~~text
agent-vendor.jar
  vendor/internal/bytecode/ClassReader.class
  vendor/internal/bytecode/ClassWriter.class
~~~

This may be relocated ASM. Standard dependency trees will not show the original ASM artifact.

Inspect JAR contents:

~~~bash
jar --list --file agent-vendor.jar
~~~

Combine:

- Manifest.
- SBOM (if available).
- Release notes.
- Vendor dependency disclosures.
- Stack traces or plugin source.
- Real class-file 71 testing.

**Never guess a version solely from package names.** A shaded build may rename classes or patch internal source code.

### 9.1. Forcing a Version Does Not Fix Shaded JARs

Adding a newer ASM 9.11.1 dependency to your project usually **does not override** ASM bytes embedded inside an agent JAR.

You must upgrade **the vendor agent/plugin itself** or switch to a supported alternative.

## 10. Java Agents and the Instrumentation API

Java provides module **`java.instrument`**, offering:

- **`Instrumentation`**: registers transformers, checks capabilities, and supports retransform/redefine within limits.
- **`ClassFileTransformer`**: callback processing class bytes before definition or during retransformation.
- **`ClassDefinition`**: class-byte payloads for redefinition.
- **`UnmodifiableClassException`** and **`IllegalClassFormatException`**: specific error cases.

~~~mermaid
flowchart TD
    A["java -javaagent:agent.jar"]
    B["JVM reads Premain-Class"]
    C["Invokes premain(String, Instrumentation)"]
    D["Agent registers transformer"]
    E["Application class is loaded"]
    F["JVM invokes transform"]
    G{"Does transformer modify bytes?"}
    H["return null: keep unchanged"]
    I["return new byte[]: apply transform"]
    J["JVM verifies and defines class"]
    A --> B --> C --> D --> E --> F --> G
    G -->|No| H --> J
    G -->|Yes| I --> J
~~~

### 10.1. Startup Agents vs. Dynamic Agents

| Mechanism | Timing | Entry Point / Manifest |
|---|---|---|
| **`-javaagent`** | At JVM startup | **`Premain-Class`** and **`premain`** |
| **Dynamic agent loading** | Running JVM | **`Agent-Class`** and **`agentmain`** |
| **`Launcher-Agent-Class`** | Agent bundled in executable JAR under supported launchers | **`agentmain`** before application `main` |

An agent can implement both `premain` and `agentmain`, though initialization paths and loading permissions must still be tested separately.

## 11. Example Agent That Only Observes Class Loading

This is the simplest example verifying that a startup agent can install a transformer. It **does not modify bytecode**, isolating packaging and classloading issues from complex transformations.

Create **`demo/agent/LoggingAgent.java`**:

~~~java
package demo.agent;

import java.lang.instrument.ClassFileTransformer;
import java.lang.instrument.Instrumentation;
import java.security.ProtectionDomain;

public final class LoggingAgent {

    public static void premain(
            String options,
            Instrumentation instrumentation
    ) {
        System.out.println("[agent] installed");

        instrumentation.addTransformer(
            new ClassFileTransformer() {
                @Override
                public byte[] transform(
                        Module module,
                        ClassLoader loader,
                        String className,
                        Class<?> classBeingRedefined,
                        ProtectionDomain domain,
                        byte[] bytes
                ) {
                    if ("demo/app/Main".equals(className)) {
                        System.out.println(
                            "[agent] observed demo/app/Main"
                        );
                    }

                    return null;
                }
            }
        );
    }
}
~~~

Create **`demo/app/Main.java`**:

~~~java
package demo.app;

public final class Main {
    public static void main(String[] args) {
        System.out.println("[app] hello Java 27");
    }
}
~~~

### 11.1. Packaging the JAR

Compile inside a lab directory:

~~~bash
javac -d out demo/agent/LoggingAgent.java demo/app/Main.java
~~~

Create text file **`agent.mf`**:

~~~text
Manifest-Version: 1.0
Premain-Class: demo.agent.LoggingAgent

~~~

Ensure there is a trailing blank line in the manifest file. Then:

~~~bash
jar --create --file logging-agent.jar --manifest agent.mf -C out demo/agent
java -javaagent:logging-agent.jar -cp out demo.app.Main
~~~

Illustrative output:

~~~text
[agent] installed
[agent] observed demo/app/Main
[app] hello Java 27
~~~

This is expected example output, not an actual execution capture from authoring this lesson.

### 11.2. What Does This Test Verify?

- The JVM locates **`Premain-Class`**.
- The agent starts before the application's `main`.
- The transformer observes classes using slash-separated **internal names**.
- Returning **`null`** leaves bytecode untouched.
- Manifest or missing-module issues are isolated from complex parser/transformer bugs.

It **does not prove** the agent supports every class or injects valid code. Separate tests are required for real transformers.

## 12. Key Contract of `ClassFileTransformer`

The callback receives module, classloader, class name, protection domain, and class bytes. During **redefine/retransform**, it also receives the class being replaced.

| Return Value | Meaning |
|---|---|
| **`null`** | Do not transform the class |
| **Valid new `byte[]`** | Replace class bytes per contract |
| **Thrown exception** | The JVM may proceed with subsequent transformers; do not treat exceptions as a reliable abort mechanism |

**Never mutate the input `classfileBuffer` array in place.** Javadoc requires returning a newly allocated byte array if the class is actually transformed.

Inside the callback, avoid triggering loading/resolution of the class currently being transformed, which can produce hard-to-diagnose **`ClassCircularityError`** or **`LinkageError`**.

### 12.1. Safe Filter Transformer Example

~~~java
@Override
public byte[] transform(
        Module module,
        ClassLoader loader,
        String className,
        Class<?> redefined,
        java.security.ProtectionDomain domain,
        byte[] classBytes
) {
    if (!"demo/app/Main".equals(className)) {
        return null;
    }

    // Perform transformation only once scope is verified.
    // Return null if no byte changes are needed.
    return null;
}
~~~

This snippet illustrates a method inside a `ClassFileTransformer`, not a standalone class.

## 13. Multiple Agents: Transformation Order Must Be Tested

An application may launch with:

~~~bash
java -javaagent:coverage-agent.jar -javaagent:apm-agent.jar -jar app.jar
~~~

Startup agents are invoked in launcher command-line order. Transformers are applied according to registration groups and order. When one transformer returns modified bytes, subsequent transformers can receive the already-transformed bytes.

Common issues:

- JaCoCo and APM both instrument the same method.
- Agent A generates a helper class and Agent B tries to instrument that helper.
- A tool assumes stack map frames remain unchanged.
- Agents work at startup yet fail during retransformation.
- A new agent conflicts with the test mocking backend.

A test pass should cover:

1. **No agents**.
2. **Coverage only**.
3. **APM/tracing only**.
4. **Mocking/test instrumentation only**, per use case.
5. **Production-equivalent combination**.
6. **Reordered flags** solely for investigation when permitted, never changing production order blindly.

## 14. Retransform and Redefine Have Limits

**`Instrumentation.retransformClasses(...)`** reapplies the transformation pipeline to already-loaded classes. **`Instrumentation.redefineClasses(...)`** accepts replacement class definitions per JVM rules.

They cannot be used arbitrarily to overhaul entire class schemas.

Example capability checks:

~~~java
static void checkCapabilities(
        java.lang.instrument.Instrumentation inst
) {
    System.out.println(
        inst.isRetransformClassesSupported()
    );

    System.out.println(
        inst.isRedefineClassesSupported()
    );
}
~~~

Manifest attributes can declare:

~~~text
Premain-Class: demo.agent.LoggingAgent
Can-Retransform-Classes: true
Can-Redefine-Classes: true

~~~

This is only a template when an agent **requires and supports** those capabilities; avoid enabling unnecessary privileges.

### 14.1. Changes Typically Disallowed

In standard HotSpot, retransform/redefine do not freely allow:

- Adding or removing fields.
- Adding or removing methods, or changing method signatures.
- Changing superclasses or interfaces in unsupported ways.
- Altering class schema constraints disallowed by the JVM.

Replacing method bodies within allowed limits must still preserve valid verification, stack map frames, and class semantics.

### 14.2. Checking Before Calling

~~~java
if (inst.isRetransformClassesSupported()
        && inst.isModifiableClass(targetClass)) {
    inst.retransformClasses(targetClass);
}
~~~

`inst` and `targetClass` are managed by the agent. Production code must add exception handling, lifecycle guards, and proper permissions.

**Never** attempt to retransform every loaded class in production just to see if retransformation works.

## 15. Dynamic Attach and JEP 451

Since JDK 21, **JEP 451** has prepared the platform to restrict dynamic agent loading. The JVM may emit **warnings when an agent attaches after startup**; the platform direction requires application owners to opt into runtime bytecode modification explicitly.

In Java 27:

- **`-javaagent`** at startup remains the standard mechanism.
- Dynamic agent loading still works where allowed, subject to configured warnings and controls.
- Plans to **disallow it by default in a future release** do not mean every Java 27 JVM forbids it by default today.
- **`-XX:+EnableDynamicAgentLoading`** explicitly enables dynamic loading on supporting JVMs and should be used only when required and governed.

A forward-compatibility check:

~~~bash
java -XX:-EnableDynamicAgentLoading -jar app.jar
~~~

If a framework self-attaches an agent for mocking or instrumentation with no fallback, this test immediately exposes that dependency.

**Do not** enable automatic self-attach or disable integrity controls as a default fix. Whenever possible, configure agents at startup or upgrade libraries to supported integrations.

## 16. Class-File API vs. ASM and Byte Buddy

| Criterion | Class-File API | ASM | Byte Buddy |
|---|---|---|---|
| Built into JDK | Yes, since Java 24 | No | No |
| Abstraction level | Class model/build/transform | Bytecode visitor/tree | High-level codegen/agent/advice |
| Usable directly on Java 17/21 | No | Version-dependent | Version-dependent |
| Class-file 71 dependency | Supported by JDK 27 | Requires compatible ASM | Requires compatible Byte Buddy and deps |
| Use case | Tools targeting modern JDKs only | Fine-grained parsing/transforms | Mocking, proxies, runtime agents |

**Not every project should replace ASM/Byte Buddy with the Class-File API.** Decide based on minimum supported Java version, API stability, framework requirements, and maintainability.

## 17. Test Toolchain: Mockito, JaCoCo, and PIT

Java 27 may run standard unit tests cleanly while a mock engine or coverage agent fails separately.

~~~text
JUnit Jupiter tests
  |
  +-- Mockito / mock maker
  |     |
  |     +-- Byte Buddy and instrumentation
  |
  +-- JaCoCo agent
  |     |
  |     +-- ASM and bytecode instrumentation
  |
  +-- PIT mutation testing
        |
        +-- Bytecode analysis and mutators
~~~

### 17.1. Mockito and Inline Mocks

Some Mockito features rely on instrumentation to mock **`final` classes**, **`record` types**, or methods that traditional subclassing cannot handle as expected.

After upgrading:

1. Identify the actual Mockito version resolved.
2. Identify the resolved Byte Buddy and agent versions.
3. Run tests mocking **interfaces**, **classes**, and `final` types actually used in the project.
4. Run under JDK 27 and appropriate dynamic-agent policies.
5. If failures occur only on `final` types, inspect the inline mock maker/agent before editing business code.

Prefer constructor injection and interface test doubles where appropriate. Instrumentation is not mandatory for every unit test.

### 17.2. JaCoCo

**JaCoCo 0.8.16** announced official support for Java 27 class files. When updating, check:

- The plugin/agent version actually loaded inside the **test JVM**.
- That the test suite completes without class-71 instrumentation failures.
- That reports contain accurate class, branch, and line coverage.
- That generated classes, records, lambdas, and transformed code appear properly scoped.
- That running alongside mocking or APM agents does not yield empty reports or dropped classes.

**Passing tests do not guarantee the coverage agent worked.** A build can pass tests while skipping the JaCoCo agent or failing to collect execution data.

### 17.3. PIT Mutation Testing

PIT creates mutants by transforming bytecode and re-running affected tests, making it particularly sensitive to **bytecode versions** and **test runner adapters**.

Verify PIT versions, Maven/Gradle plugins, JUnit adapters, and bundled libraries. Never assume any PIT release supports Java 27 merely because JUnit tests pass.

A proper smoke check verifies:

- Original unit tests PASS.
- The mutation engine discovers mutants in target classes.
- Mutants show **KILLED/SURVIVED** rather than an empty report due to misconfigured scope.
- Zero class-format or unsupported-bytecode errors occur.
- Runtime and memory usage fit CI budgets.

## 18. Module Access and Strong Encapsulation

Java 27 continues enforcing the **Java Platform Module System (JPMS)**. An agent or parser may understand class file 71 yet still be blocked when reflecting on private fields or internal JDK types.

Typical messages:

~~~text
java.lang.reflect.InaccessibleObjectException
java.lang.IllegalAccessError
~~~

Distinguish:

| Mechanism | Role |
|---|---|
| **`exports`** | Allows access to public types/members per module rules |
| **`opens`** | Allows deep reflection into a package for permitted modules |
| **`--add-exports`** | Adds an export in controlled runtime settings |
| **`--add-opens`** | Adds scoped reflective access |
| **`Instrumentation.redefineModule`** | Trusted agents can expand module edges per contract |

### 18.1. Application-Owned Module Example

~~~java
module demo.application {
    exports demo.application.api;
    opens demo.application.model to demo.mapper;
}
~~~

This is a conceptual configuration example, not an existing application file.

If a library only needs public APIs, do not open private packages just to silence an error.

For temporary migrations, consider a scoped **`--add-opens`** option:

~~~bash
java --add-opens demo.application/demo.application.model=ALL-UNNAMED -jar app.jar
~~~

Document the reason, package, beneficiaries, and replacement plan. **Never** open all JDK packages to all modules using a flag list copied from the Internet.

### 18.2. Why Not Use `--illegal-access`?

The **`--illegal-access`** flag served a legacy transitional phase; in Java 27, it is **obsolete** and not a valid way to bypass strong encapsulation. Upgrading libraries or adding scoped module configuration is the right path.

## 19. Detecting Internal API Usage with `jdeps`

**`jdeps`** is the standard tool for analyzing static class-file dependencies.

~~~bash
jdeps --jdk-internals suspicious-library.jar
~~~

Inspect module dependencies:

~~~bash
jdeps --list-deps suspicious-library.jar
~~~

With additional classpath dependencies:

~~~bash
jdeps --class-path "libs/*" --jdk-internals suspicious-library.jar
~~~

Output identifies components depending on internal JDK APIs.

**Limitation:** `jdeps` mainly analyzes static class-file links. String-based reflection, dynamically generated bytecode, or native calls may not fully appear. Thus, `jdeps` does not replace integration tests.

When finding dependencies on **`jdk.internal.*`** or non-public APIs:

1. Check whether the maintainer published a version migrated to public APIs.
2. Prefer upgrading the library or replacing the component.
3. Track un-upgradable cases as managed risks.
4. Never treat internal API access as a future compatibility guarantee.

## 20. Java 27 and Custom Runtime Images

Applications using **`jlink`** may run on a runtime image missing modules present in a full development JDK.

Notable modules to check:

| Module | When It May Be Needed |
|---|---|
| **`java.instrument`** | Java instrumentation API |
| **`java.management`** | Management APIs used by agents/apps |
| **`jdk.jfr`** | JFR APIs and custom events |
| **`jdk.attach`** | Attach API in supported environments |
| **`java.compiler` / `jdk.compiler`** | Compiler tools or compiler services if used by app |
| Application modules | Modules actually required by frameworks |

Check with:

~~~bash
java --list-modules
~~~

Do not treat the absence of the **`jcmd`** CLI binary in a runtime image as proof that the JVM lacks instrumentation or JFR support. Minimal runtime images typically omit developer CLI tools from the full JDK.

**Do not add all JDK modules "just to be safe,"** as that inflates image size and operational surface. Build images from real dependencies and smoke test the exact distributed image.

## 21. Multi-Release JARs

A JAR can hold multiple variants of the same class:

~~~text
META-INF/MANIFEST.MF
demo/Example.class
META-INF/versions/9/demo/Example.class
META-INF/versions/17/demo/Example.class
META-INF/versions/21/demo/Example.class
META-INF/versions/27/demo/Example.class
~~~

With manifest **`Multi-Release: true`**, the Java runtime selects the matching class according to multi-release JAR rules. A scanner reading only base classes may miss the class actually loaded by Java 27.

Inspect contents:

~~~bash
jar --list --file library.jar
~~~

Run `jdeps` targeting the multi-release version:

~~~bash
jdeps --multi-release 27 library.jar
~~~

That is an analysis command; it **does not** convert an old library into one supporting Java 27.

For JARs containing classes from multiple versions, verify:

- Which branch the JVM loads.
- Whether the bytecode parser can read the selected branch.
- Whether code coverage maps back to source accurately.
- Whether APM/agents transform the right class version.

## 22. Distinguishing Common Errors

| Error or Symptom | Likely Cause | Next Check |
|---|---|---|
| **`Unsupported class file major version 71`** | Outdated ASM/Byte Buddy/build plugin parser | Classpath, shaded JARs, release notes |
| **`UnsupportedClassVersionError`** | JVM loading class with unsupported binary version | JVM runtime, major version |
| **`ClassFormatError`** | Malformed class bytes or transformer emitted invalid data | Original/transformed bytes, parser |
| **`VerifyError`** | Invalid `StackMapTable`, control flow, or stack types | Transformer/frames/verifier |
| **`ClassCircularityError`** | Agent inadvertently loaded a related class during transform | Stack trace and callback |
| **`NoClassDefFoundError`** | Class/dependency could not load/link | Classpath, module path, dependencies |
| **`NoSuchMethodError`** | Binary API mismatch across versions | Resolved version and loaded classes |
| **`InaccessibleObjectException`** | JPMS denies deep reflection | Targeted module `opens`, library upgrade |
| **`IllegalAccessError`** | Unauthorized member/type linkage | Module access and bytecode |
| **`UnmodifiableClassException`** | JVM forbids modifying the class | `isModifiableClass`, capabilities |
| **`Agent failed to initialize`** | Wrong manifest, agent entry point, or dependencies | `Premain-Class`, classpath, agent logs |
| **`Inline mock maker cannot initialize`** | Incompatible Byte Buddy/agent/attach policy | Mockito backend and agent configs |
| **Empty coverage report** | Tests ran without agent, agent crashed, or wrong scope | Startup args, test JVM, execution data |
| **APM emits no spans** | Agent failed to instrument or lacks framework support | Logs, agent version, integration smoke |
| **Fails only with multiple agents enabled** | Transform ordering or helper class conflicts | Run each agent singly, then combined |

### 22.1. Parser Error vs. JVM Load Error

If a stack trace shows:

~~~text
org.objectweb.asm.ClassReader
IllegalArgumentException: Unsupported class file major version 71
~~~

the error likely originates from a **class-file parsing library**.

If you see:

~~~text
java.lang.UnsupportedClassVersionError
~~~

the JVM itself may be refusing to **load** the file because an older Java runtime does not support that version.

These two errors require different fixes. Never read only the last log line; identify **the first failing component and its class loader**.

## 23. Investigation Workflow for a Class-File Version 71 Error

When encountering:

~~~text
Unsupported class file major version 71
~~~

Investigate in order:

1. Record **`java -version`** of the actual runtime.
2. Record compiler JDK, Gradle daemon JDK, and test process JDK.
3. Run **`javap -verbose`** on the reported class file.
4. Locate the first stack trace identifying which parser threw the error.
5. Run Maven/Gradle dependency resolution in **the exact failing configuration/classloader**.
6. Inspect agent JARs and shaded bytecode libraries.
7. Cross-check release notes of the actually loaded version.
8. Upgrade the exact library or plugin rather than forcing versions blindly.
9. Run canary tests that read, transform, mock, and instrument real version-71 classes.
10. Re-run the full agent combination.
11. Compare coverage/telemetry outputs, not just startup status.
12. Assess performance impact and prepare rollback.

**Do not upgrade every dependency at once** if you can isolate the failure to reduce risk. Once isolated, upgrade intentionally in groups with before/after measurements.

## 24. Building a Canary Class Suite

A compatibility test suite should represent the actual class constructs your frameworks process.

Example **`CanaryOrder.java`**:

~~~java
package demo.canary;

import java.util.List;

public record CanaryOrder(
    String id,
    List<String> tags
) {
    public String label() {
        return id + ":" + tags.size();
    }
}
~~~

This example uses stable language features:

- Record.
- Generic type declaration.
- Accessors.
- Method body with string concatenation.

When your application uses them, also add:

- Sealed classes.
- Stable pattern matching.
- Lambdas and method references.
- Annotations and type-use annotations.
- Classes that get proxied or mocked.
- Custom classloaders and multi-release JARs.

### 24.1. What Canaries Must Verify

1. Compile with **`--release 27`**.
2. Confirm major version 71.
3. Java 27 JVM loads the class.
4. Parsers/tools read the class without throwing.
5. Code generators create valid proxies/mocks.
6. Coverage agents capture execution data.
7. APM agents record expected metrics/spans.
8. If retransform is used, capabilities and class scopes are valid.
9. Results stay accurate with all agents active under concurrency tests.

A test that merely boots the JVM **is insufficient**.

## 25. Upgrade Test Matrix

| Check | Old JDK Baseline | Java 27, No Agents | Java 27, Full Agents |
|---|---|---|---|
| Compile and unit tests | Record actual | Must PASS | Must PASS |
| Class loading | Record actual | Must PASS | Must PASS |
| Version-71 bytecode parser | N/A unless needed | Must PASS | Must PASS |
| Runtime proxies/mocks | Record actual | Must PASS | Must PASS |
| JaCoCo execution data | Record actual | Per test config | Must PASS |
| APM tracing/metrics | Record actual | N/A | Must PASS |
| Module access | Record actual | Must PASS | Must PASS |
| Integration tests | Record actual | Must PASS | Must PASS |
| p95/p99 and CPU overhead | Baseline | Comparison mark | Within budget |
| Startup and shutdown | Record actual | Must PASS | Must PASS |
| Recovery/rollback | Runbook ready | Runbook ready | Runbook ready |

**"Must PASS" is a target criterion**, not an observed execution result for a specific project.

### 25.1. Layered Execution

- **Tier 1:** JDK 27 and app with no agents to isolate runtime issues.
- **Tier 2:** Enable one agent alone to isolate that component.
- **Tier 3:** Enable each other agent individually.
- **Tier 4:** Enable all agents in exact production order.
- **Tier 5:** Verify load tests, latency, GC, and correctness.
- **Tier 6:** Canary deployment and production metric monitoring.

### 25.2. Rollback Criteria

Define early:

- Repeated class-loading errors or startup exceptions.
- Loss of mandatory coverage or telemetry data.
- p99 latency breaching agreed thresholds.
- Significant CPU/heap spikes caused by an agent.
- Inability to disable a failing agent or revert to the old JDK within the required window.

Do not wait for an outage to design rollback.

## 26. Inventorying Startup Arguments and Live Environments

Agents can enter from outside build files:

- **`-javaagent`** in the launch command.
- **`JAVA_TOOL_OPTIONS`**.
- **`JDK_JAVA_OPTIONS`**.
- Container entrypoints and startup scripts.
- Platform/APM auto-injection.
- Build plugins forking test JVMs.
- IDE or CI runtime configurations.

On a JVM with appropriate privileges:

~~~bash
jcmd <pid> VM.command_line
~~~

Replace **`<pid>`** with a valid PID. When archiving command lines, **redact tokens, passwords, and sensitive paths**.

Maintain a summary sheet:

~~~text
Application build:        commit or release
JDK vendor/build:         Java 27 + patch version
Build tool:               Gradle/Maven version
Compile target:           --release 27
ASM/Byte Buddy:           resolved versions
JaCoCo/Mockito/PIT:       versions + plugins
APM/agent:                vendor version + checksum
JVM flags/agent order:    secrets redacted
Container image:          immutable image digest
~~~

## 27. Security and Integrity of Java Agents

Agents can rewrite bytecode, inspect arguments, and alter runtime execution. Treat them as **high-privilege** components, not harmless utilities.

Checklist:

- Accept agents only from approved sources.
- Verify checksums/signatures during distribution.
- Pin artifact versions and lock dependencies wherever possible.
- Never accept arbitrary agent JAR URLs from users.
- Restrict who can modify launch commands and agent-bearing environments.
- Never log plaintext credentials or user data into spans.
- Govern opened modules and native/attach privileges.
- Monitor security advisories for ASM/Byte Buddy/agent vendors.
- Test updates and maintain independent rollback for agents.

**Compatibility is not merely "doesn't crash."** An agent must be secure, traceable to a trusted source, and preserve data-access policies.

## 28. Anti-Patterns to Avoid

| Anti-Pattern | Why Dangerous | Replace With |
|---|---|---|
| Checking only `java -version` | Misses build plugins and agents | Process/JDK matrix |
| Editing 2 bytes of the class header | Can yield invalid bytecode | Upgrade parser or compile for target |
| Upgrading ASM directly and stopping | Shaded ASM stays outdated | Upgrade vendor plugin/agent |
| Using libraries without Java 27 support claims | Prone to parse/transform failures | Release notes + canary |
| Skipping coverage report checks | Agent fails silently while tests pass | Assert non-empty coverage data |
| Enabling all agents simultaneously first | Hard to isolate fault source | Test agents singly then combined |
| Silencing dynamic-agent warnings | Masks integrity debt | Identify and eliminate self-attach |
| Opening all `java.base` packages | Grants excessive access | Public APIs / scoped `opens` |
| Using `--illegal-access` | Mechanism is obsolete | Upgrade framework/module config |
| Mutating input `classfileBuffer` in place | Violates `ClassFileTransformer` contract | Return a fresh `byte[]` |
| Transforming core JDK classes arbitrarily | Circularity/linkage errors | Narrow class filter scope |
| Assuming `redefine` can add fields | JVM enforces schema limits | Respect JVM capabilities |
| Ignoring multi-release JARs | Misses real Java 27 classes | Inspect JAR version branches |
| Checking only dependency trees | Misses shaded/embedded libs | Inspect vendor JARs/SBOMs |
| Not measuring agent overhead | Can degrade tail latency | A/B compare on identical load |
| Installing unverified agents | Supply-chain risk | Artifact and checksum policy |

## 29. Practical Exercises

### Exercise A — Inspect Class Versions

1. Compile **`Greeting.java`** with **`javac --release 27`**.
2. Run **`javap -verbose`** to read major/minor versions.
3. Run **`ClassFileInspector`** and compare results.
4. Recompile the same code with **`--release 21`**.
5. Explain why observing 65 and 71 alone does not prove an older parser supports both.

### Exercise B — Java Agent Startup

1. Write **`LoggingAgent`** and **`Main`** in a lab folder.
2. Create a manifest with **`Premain-Class`**.
3. Package the agent JAR and launch with **`-javaagent`**.
4. Verify the agent observes **`demo/app/Main`** by internal name.
5. Re-run without the agent to compare.
6. Explain why **`return null`** means no transformation.

### Exercise C — Locate Shaded Dependencies

Suppose a system has:

~~~text
Build plugin    -> ASM version A
Test runtime    -> Mockito + Byte Buddy version B
Coverage agent  -> JaCoCo + ASM version C
APM agent JAR   -> shaded ASM version D
~~~

Perform:

1. Inspect the dependency tree.
2. Inspect the APM agent's JAR, manifest, and release notes.
3. Build a table of versions and classfile-71 support.
4. Confirm actual JVM versions for build, test, and runtime.
5. Run a test mocking a record and a `final` class.
6. Run tests with JaCoCo first, then with APM.
7. Measure coverage/telemetry outputs and p95 latency.
8. Identify components needing upgrades and draft a rollback plan.

### Exercise D — Analyze Three Errors

Classify:

~~~text
Unsupported class file major version 71
java.lang.reflect.InaccessibleObjectException
java.lang.UnsupportedClassVersionError
~~~

For each error, document:

- Which component can throw it.
- What data to collect.
- Which tools/commands to run.
- Safe remediation.
- Test signals sufficient to confirm resolution.

## 30. Self-Check Questions

1. Which class-file major version does Java 27 use?
2. Why can the JVM understand class 71 while an older ASM version cannot?
3. How does **`--release 21`** differ from running tests on JDK 21?
4. In which Java version did the standard Class-File API become available?
5. Why does shaded ASM not show up in a normal dependency tree?
6. Which JaCoCo release officially confirmed Java 27 support?
7. How do **`premain`** and **`agentmain`** differ in timing?
8. Which manifest key does a Java agent JAR need for **`-javaagent`**?
9. What does returning **`null`** from `ClassFileTransformer` mean?
10. Why must you never mutate the input `classfileBuffer` in place?
11. What risks arise when two agents transform the same method?
12. Can `retransform` arbitrarily add a field?
13. What does the JEP 451 dynamic agent loading warning mean?
14. How does **`--add-exports`** differ from **`--add-opens`**?
15. Why is **`--illegal-access`** no longer a valid fix on Java 27?
16. What does **`jdeps --jdk-internals`** detect, and what does it miss?
17. Why do multi-release JARs require separate inspection?
18. Does an empty JaCoCo report prove the test suite failed to run?
19. What should you test to confirm an APM agent operates properly?
20. Why must Java agents undergo supply-chain controls?

## 31. Key Takeaways

- Java 27 uses class-file **major 71**.
- Verify **JDK runtime, compiler/build, bytecode parsers, agents, and module access** altogether.
- **Class-File API** in **`java.lang.classfile`** has been standard since Java 24.
- Evaluate ASM, Byte Buddy, JaCoCo, PIT, Mockito, and APM agents by the version **actually loaded**.
- **ASM 9.11.1**, **JaCoCo 0.8.16**, and **Byte Buddy 1.18.x** releases are key milestones to cross-check for Java 27 as of late 2026.
- **Shaded libraries** may stay hidden from dependency trees.
- Startup **`-javaagent`** uses **`premain`**; dynamically loaded agents use **`agentmain`** where permitted.
- **JEP 451** warns about dynamic agent loading; do not assume self-attach remains unconditionally allowed long-term.
- **`ClassFileTransformer`** returns **`null`** to keep bytes unchanged or a **valid new `byte[]`** to transform.
- **Retransform/redefine** have strict limits and cannot alter class schemas arbitrarily.
- Parser failures, JVM class-loading failures, and JPMS encapsulation failures are distinct error classes.
- Use **`javap`**, **Class-File API**, **`jdeps`**, dependency inspection, and smoke tests.
- Verify **coverage, mocking, telemetry, and correctness when agents run together**.
- Sign off on an upgrade only with **test evidence, performance baselines, and rollback**.

## References

- [Java SE 27 — JVM Specification, Class File Format](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-4.html)
- [Java SE 27 API — ClassFile](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html)
- [Java SE 27 API — ClassModel](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassModel.html)
- [Java SE 27 API — java.lang.instrument](https://docs.oracle.com/en/java/javase/27/docs/api/java.instrument/java/lang/instrument/package-summary.html)
- [Java SE 27 API — Instrumentation](https://docs.oracle.com/en/java/javase/27/docs/api/java.instrument/java/lang/instrument/Instrumentation.html)
- [Java SE 27 API — ClassFileTransformer](https://docs.oracle.com/en/java/javase/27/docs/api/java.instrument/java/lang/instrument/ClassFileTransformer.html)
- [Java SE 27 — javap command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javap.html)
- [Java SE 27 — jdeps command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeps.html)
- [Java SE 27 — Java launcher](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html)
- [OpenJDK JEP 484 — Class-File API](https://openjdk.org/jeps/484)
- [OpenJDK JEP 451 — Prepare to Disallow Dynamic Loading of Agents](https://openjdk.org/jeps/451)
- [ASM — Versions and Release Notes](https://asm.ow2.io/versions.html)
- [JaCoCo — Change History](https://www.jacoco.org/jacoco/trunk/doc/changes.html)
- [Byte Buddy — Java Version Compatibility](https://github.com/raphw/byte-buddy#java-version-compatibility)
- [Byte Buddy — Release Notes](https://github.com/raphw/byte-buddy/blob/master/release-notes.md)
