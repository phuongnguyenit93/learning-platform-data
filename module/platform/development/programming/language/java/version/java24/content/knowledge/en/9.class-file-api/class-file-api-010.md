# Verifying Bytecode and Evaluating Integration with Instrumentation or Bytecode Libraries

> **Chapter:** Class-File API  
> **Learning Module:** `JAVA_VERSION_JAVA24` — exploring practical Java 24 capabilities on newer JDKs, choosing standard APIs, proper testing, and appropriate upgrades.  
> **Reference Date:** 29/11/2026. **The Class-File API became a standard API in JDK 24** via [JEP 484](https://openjdk.org/jeps/484), residing in module `java.base`, package `java.lang.classfile`. This API continues to be present in JDK 25–27. This lesson uses current public interfaces; it does not use `com.sun.tools.classfile` or `jdk.internal.org.objectweb.asm` as production dependencies.

## 1. When Must Bytecode Be Verified?

A `.class` file is binary data conforming to the **Java Virtual Machine Specification (JVMS)**, not Java source code. Compiling with `javac` produces bytecode; however, real-world applications may also receive bytecode from:

- ORM, proxy, mocking, or dependency-injection frameworks generating classes at runtime.
- Observability agents (APM, tracing, coverage, profiling) injecting calls into methods when classes are loaded or retransformed.
- Build tools performing code generation, shading, obfuscation, or annotation/metadata adjustments.
- Bytecode libraries such as ASM or Byte Buddy rewriting, transforming, and generating classes.
- Third-party plugins or JARs compiled with a different Java version than the deployed runtime.

Invalid bytecode can cause `ClassFormatError`, `VerifyError`, or linkage failures when the JVM loads a class; structurally valid bytecode with wrong business semantics can still return wrong results, emit wrong logs, or introduce security flaws. Therefore, verification must span **multiple layers**, not merely calling `parse()` or `verify()`.

| Verification Layer | Tool / Mechanism | Question Answered |
|---|---|---|
| **Format and readability** | `ClassFile.of().parse(bytes)` | Are the bytecode structure and version supported by the running Class-File API/JDK? |
| **Bytecode verification** | `ClassFile.of().verify(bytes)` | Are class and instruction verification constraints detectable by the verifier satisfied? |
| **Content inspection** | `ClassModel`, `MethodModel`, `javap -c -v` | Do class names, methods, opcodes, descriptors, annotations, stack maps, and metadata match expectations? |
| **Loadability / linkage** | Run JVM with actual classpath/module path and dependencies | Does the target JVM accept, load, link the class, and resolve references? |
| **Behavior and compatibility** | Unit/integration tests, agent tests, benchmarks | Do methods behave correctly, does the agent preserve semantics, and do latency/startup stay within limits? |

**Key distinction:** `ClassFile.verify(...)` returns a list of verification errors it detects; an empty list **does not** prove every dependency is present, every call will link successfully, the application has no logic bugs, or every JVM implementation behaves identically. Conversely, `javap` helps humans inspect bytecode but also **does not replace** runtime checks.

## 2. Standard Class-File API Since Java 24: Key Components

The Class-File API consists of packages `java.lang.classfile`, `java.lang.classfile.attribute`, `java.lang.classfile.constantpool`, and `java.lang.classfile.instruction`; all belong to the standard `java.base` module.

| API | Role | Verification Notes |
|---|---|---|
| `ClassFile.of()` | Creates a class-file processing context with default options. | Resolver/attribute/stack-map options need tuning when the environment differs from defaults. |
| `ClassFile.parse(byte[])`, `parse(Path)` | Parses bytes into a `ClassModel`. | **Lazy** model: accessing components later can still throw `IllegalArgumentException`. |
| `ClassModel` | Accesses version, class name, fields, methods, and attributes. | Structural description model; not equivalent to a JVM-loaded `Class<?>`. |
| `MethodModel`, `CodeModel`, instruction interfaces | Reads method descriptors, instruction blocks, calls, and field accesses. | Requires understanding JVMS, operand stack, local variables, and label/branch targets. |
| `ClassFile.verify(byte[]/ClassModel/Path)` | Runs the class-file checker and returns `List<VerifyError>`. | May require an appropriate `ClassHierarchyResolver`; still requires testing on the target JVM. |
| `ClassFile.transformClass(...)`, `ClassTransform` | Emits a new class from a model and a transform. | Output is a new byte array; never assume it is byte-for-byte identical to the input. |
| `ClassFile.StackMapsOption` | Controls generation/reuse of stack-map frame information. | Default `STACK_MAPS_WHEN_REQUIRED`; control-flow edits require verification testing. |
| `ClassFile.ClassHierarchyResolverOption` | Specifies the class hierarchy resolver during verification/stack-map generation. | Default resolver uses the system class loader, which may **not see** app/plugin/agent classes. |

These APIs are not preview in JDK 24. Examples using `ClassFile.of()` and `verify()` compile with `javac --release 24` without `--enable-preview` or incubator modules.

### 2.1. Identifying Class-File Versions

Version fields in the class header consist of `major_version` and `minor_version`. Common milestones:

| Java Target | Major Version | Runtime Impact |
|---|---:|---|
| Java 21 | **65** | Java 21 runtimes read matching classes, provided there is no preview incompatibility. |
| Java 24 | **68** | Classes compiled for Java 24 do not run directly on a Java 21 JVM. |
| Java 25 | **69** | Java 25 target classes require a JVM supporting that format. |
| Java 26 | **70** | Requires a runtime supporting this target. |
| Java 27 | **71** | Requires a runtime supporting this target. |

For classes using preview features, `minor_version = 65535` marks preview and creates a **strict binding to that exact Java version**. The standard Class-File API in JDK 24 **does not imply** that classes it processes are preview classes; only inputs actually compiled with preview features follow that rule.

**Do not rely on the major number alone to conclude bytecode is completely compatible.** Library APIs, JVM characteristics, dynamic linkage, and interactions with other agents still apply.

## 3. Offline Bytecode Verification Tool: Runnable Example from JDK 24+

Goal: read a `.class` file from disk, run the verifier, print the class name and method list, and exit with a non-zero status code if errors are found.

File `ClassAudit.java`:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

public final class ClassAudit {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            System.err.println("Usage: java ClassAudit <file.class>");
            System.exit(2);
        }

        Path path = Path.of(args[0]);
        byte[] original = Files.readAllBytes(path);
        ClassFile api = ClassFile.of();

        try {
            List<VerifyError> problems = api.verify(original);
            if (!problems.isEmpty()) {
                for (VerifyError problem : problems) {
                    System.err.println("VERIFY: " + problem.getMessage());
                }
                System.exit(1);
            }

            // Parsing/accessing may still uncover errors due to the lazy model.
            ClassModel model = api.parse(original);
            System.out.printf("Class: %s, version=%d.%d%n",
                    model.thisClass().asSymbol().displayName(),
                    model.majorVersion(), model.minorVersion());

            for (var method : model.methods()) {
                System.out.println("Method: "
                        + method.methodName().stringValue());
            }
            System.out.println("Class-File API verification: PASS");
        } catch (IllegalArgumentException malformed) {
            System.err.println("Unable to read class file: "
                    + malformed.getMessage());
            System.exit(1);
        }
    }
}
```

File `ExampleApp.java` for verification:

```java
public final class ExampleApp {
    public static int plusOne(int value) {
        return value + 1;
    }

    public static void main(String[] args) {
        System.out.println(plusOne(41));
    }
}
```

Compile and execute on **JDK 24 or newer**:

```bash
java --version
javac --version
javac --release 24 ClassAudit.java ExampleApp.java
java ClassAudit ExampleApp.class
java ExampleApp
```

Sample output (method order depends on bytecode):

```text
Class: ExampleApp, version=68.0
Method: <init>
Method: plusOne
Method: main
Class-File API verification: PASS
42
```

The program reads an **individual file**; for JARs, iterate entries, extract the bytes of each matching entry, and pass each byte array to `verify()`. Never use `Class.forName` "just to read bytecode": that can trigger class loading, and in some cases class initialization, causing unintended side effects.

### 3.1. If a Class File Is Corrupted or Unsupported

- `parse()` can throw `IllegalArgumentException` when the header is malformed or the version is unsupported; due to **lazy** parsing, exceptions can also arise when traversing `methods()`, `fields()`, attributes, or bytecode.
- `verify()` returns a list of `VerifyError`; it cannot be treated as the sole API for catching every abnormal input. With untrusted data, proper exception handling is still required.
- A class file can pass verification yet fail later at linkage time—for example, missing a superclass or called method. This requires testing with the full dependency graph and target JVM.
- When reading third-party code, limit file/JAR sizes, validate entry paths, and do not load untrusted bytecode into the main JVM just for diagnostics. Scan offline in an isolated environment.

## 4. Using `javap` to Cross-Check Results and Investigate Errors

`javap` is the official JDK **disassembler**, useful for comparing code before and after instrumentation:

```bash
javap -c -p ExampleApp
javap -v ExampleApp.class
javap -l ExampleApp.class
```

| Option | Observed Information |
|---|---|
| `-c` | Instructions and offsets of methods with code. |
| `-v` or `-verbose` | Constant pool, version, flags, attributes, stack maps, and other metadata. |
| `-p` | Includes private methods/fields to view compiler-generated or transformed members. |
| `-l` | Source line number and local variable tables if bytecode includes debug info. |
| `-s` | Descriptors in JVM format; useful for compatibility comparisons. |
| `--multi-release N` | Selects the corresponding class section in multi-release JARs when properly configured. |

For example, bytecode for `plusOne(int)` might contain instructions like `iload_0`, `iconst_1`, `iadd`, `ireturn`. Exact output is determined by the compiler and JDK version; **avoid writing tests that depend on exact offsets or constant-pool indices unless specifically required**.

`javap` is an inspection and analysis aid, not a substitute for `ClassFile.verify` or actual JVM class loading and execution. For multi-release JARs, determine which class variant the target runtime will select; checking only the base entry in the JAR is insufficient.

## 5. Minimal Transformation and Re-Verifying Output

This example removes the **class-level `SourceFile` attribute**. It is a small metadata transformation that leaves method bodies intact, making it ideal for understanding the **parse → transform → verify → compare** workflow. This is purely an exercise; source filenames are valuable for diagnosing stack traces, so removing them in production without a specific requirement is not recommended.

File `StripSource.java`:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassTransform;
import java.lang.classfile.attribute.SourceFileAttribute;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

public final class StripSource {
    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                    "Usage: java StripSource <input.class> <output.class>");
        }

        Path inputPath = Path.of(args[0]);
        Path outputPath = Path.of(args[1]);
        byte[] input = Files.readAllBytes(inputPath);
        ClassFile api = ClassFile.of();

        var original = api.parse(input);
        byte[] output = api.transformClass(
                original,
                ClassTransform.dropping(
                        element -> element instanceof SourceFileAttribute)
        );

        List<VerifyError> problems = api.verify(output);
        if (!problems.isEmpty()) {
            throw new IllegalStateException("Invalid output: " + problems);
        }

        Path parent = outputPath.getParent();
        if (parent != null) {
            Files.createDirectories(parent);
        }
        Files.write(outputPath, output);
        System.out.printf("Wrote %d bytes: %s%n",
                output.length, outputPath);
    }
}
```

Run:

```bash
javac --release 24 StripSource.java
java StripSource ExampleApp.class out/ExampleApp.class

javap -v ExampleApp.class
javap -v out/ExampleApp.class
java ClassAudit out/ExampleApp.class
java -cp out ExampleApp
```

Comparing results: the modified class no longer has the `SourceFile` attribute; methods and the `42` output work just as before. **Save the file according to the internal package/class path**, e.g., `out/com/example/ExampleApp.class` for `com.example.ExampleApp`. Renaming the file to `ExampleAppStripped.class` without changing the class name in the constant pool causes errors if loaded by the new name.

### 5.1. Why Not Compare `byte[]` with `Arrays.equals`?

The Class-File API may reorder the constant pool, rewrite attributes, or update related values during transformation depending on options and class structure. Two class files with **identical behavior** do not have to be byte-for-byte identical, and two files **of identical size** do not prove identical behavior.

For transformations intended to preserve logic, compare:

1. Class name, superclass, interfaces, method descriptors, flags, and annotations relied upon by the app or reflection.
2. Instructions in affected methods; state of stack maps, handlers, and branch targets.
3. Results of `ClassFile.verify`, JVM loading, and unit/integration tests.
4. Runtime behavior with actual classpath, module path, class loader, security context, and other agents.

A `ClassTransform.ACCEPT_ALL` round-trip can serve as a "read-then-rewrite" baseline to measure format diffs, but **does not** automatically prove byte or semantic equivalence in every case.

## 6. Stack Maps, Hierarchy Resolvers, and Attributes: Where Mistakes Happen Most

### 6.1. StackMapTable and Control Flow

The JVM uses stack-map frames to verify types at key bytecode locations. Inserting a branch, editing handlers, reordering calls, or changing control flow can invalidate old frame info.

The Class-File API provides `ClassFile.StackMapsOption`:

| Option | Behavior | Recommendation |
|---|---|---|
| `STACK_MAPS_WHEN_REQUIRED` (**default**) | Reuses old frames when compatible, or regenerates when needed. | Start here for most transformations. |
| `GENERATE_STACK_MAPS` | Forces regeneration of stack maps. | Useful to verify regenerability after control-flow changes; requires a valid resolver. |
| `DROP_STACK_MAPS` | Does not automatically generate stack maps. | Use only if planning to supply valid info manually; code with branches/handlers may fail verification without required frames. |

The API also offers options for dead code, dead labels, and short jumps. Never enable "drop stack maps" to dodge verifier errors; fix the bytecode or configure the resolver properly. Stack map generation can fail due to dead code, legacy constructs, or unresolvable inheritance hierarchies even when the initial format parsed cleanly.

### 6.2. The Default Resolver Is Insufficient for Many Agent Environments

`ClassFile.ClassHierarchyResolverOption` configures a custom `ClassHierarchyResolver` when generating stack maps or verifying. The Javadoc warns that the default resolver uses **core reflection via the system class loader** to look up classes by name. This may be unsuitable for:

- Applications using custom class loaders (plugin containers, application servers, OSGi).
- Module paths containing classes not on the system class loader.
- Agents transforming classes during loading, where attempting to resolve target classes can trigger circularity or `LinkageError`.
- Offline bytecode analysis tools that want to avoid **executing/loading** classes just to learn type relationships.

When generating frames for such classes, provide a resolver that sees accurate class/superclass/interface relations from tool-controlled metadata while guarding against unintended loading. **Do not assume `verify(bytes)` or transforming with default options suits every environment.**

### 6.3. Attributes and Unfamiliar Metadata

`ClassFile.AttributesProcessingOption` defaults to `PASS_ALL_ATTRIBUTES` to preserve attributes during transformation. However, some attributes reference indices/offsets/ordinals that may have shifted without the API being able to verify consistency. The JDK provides options to drop unknown/unstable attributes:

- `DROP_UNKNOWN_ATTRIBUTES`: drops attributes marked as having unknown data dependencies.
- `DROP_UNSTABLE_ATTRIBUTES`: drops attributes whose stability cannot be guaranteed across transforms.

Disabling/stripping metadata is not harmless: frameworks may rely on annotations, debug info, nestmates, records, module attributes, or extra metadata. If packages contain custom attributes, evaluate `AttributeMapper` and retention policies; many external bytecode tools maintain their own metadata conventions.

## 7. At Which Layer Does Instrumentation Actually Operate?

The Class-File API **reads and writes bytecode**. It **does not install an agent into the JVM**, request retransformation, or grant extra class-loader access. The runtime coordination layer is the **Java Instrumentation API** in module `java.instrument`.

Typical processing flow:

```mermaid
flowchart TD
  A["JVM prepares to define a class"] --> B["ClassFileTransformer.transform(...)"]
  B --> C{"Transform?"}
  C -->|"No"| D["Return null: keep current bytes"]
  C -->|"Yes"| E["Class-File API parse / transform"]
  E --> F["Return new byte[]"]
  D --> G["Next transformer (if any)"]
  F --> G
  G --> H["JVM verifies, links, and defines class"]
  H --> I["Application runs and tests behavior"]
```

A Java agent receives `Instrumentation` via `premain(...)` when the JVM starts with `-javaagent:...`; some JVMs also support `agentmain(...)` when attaching to a running process. Because dynamic agent-loading policies may evolve across JDKs, **prefer explicit startup agents** in production and check vendor/runtime policies for dynamic attach.

### 7.1. Non-Negotiable Rules of `ClassFileTransformer`

| Rule | Technical Consequence |
|---|---|
| `classfileBuffer` is input and **must not be modified in place**. | Return a new `byte[]` if transforming; return `null` when making no changes. |
| Callback runs **before the JVM verifies/defines the class**. | Invalid output can cause class loading to fail; offline and integration tests are essential. |
| `className` uses **internal form**, e.g., `com/example/Service`. | Do not match against dotted names like `com.example.Service` without converting. |
| `loader` or `className` may be `null` in certain cases. | Check for null and avoid unintended reflective class loading. |
| Multiple transformers are **chained** in a defined order. | Each transformer may receive bytes already modified by an earlier transformer, not necessarily original JAR bytes. |
| If the callback throws an exception, the JVM normally proceeds with existing bytecode as if `null` were returned. | Do not treat throwing an exception as a reliable gate to block bad classes; use logging/tests/explicit policies. |
| Retransform/redefine restricts structural class changes. | Generally cannot add/remove methods, fields, or change superclass/signatures on already-loaded classes. |
| Avoid instrumenting classes that the transformer itself must load to run. | Risks class circularity, `LinkageError`, deadlock, or infinite recursion. |

### 7.2. Example Agent Modifying Only an Attribute, Not Method Bodies

File `SourceStripAgent.java`:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassTransform;
import java.lang.classfile.attribute.SourceFileAttribute;
import java.lang.instrument.ClassFileTransformer;
import java.lang.instrument.Instrumentation;
import java.security.ProtectionDomain;

public final class SourceStripAgent {
    public static void premain(String options, Instrumentation inst) {
        inst.addTransformer(new ClassFileTransformer() {
            @Override
            public byte[] transform(
                    Module module,
                    ClassLoader loader,
                    String className,
                    Class<?> classBeingRedefined,
                    ProtectionDomain domain,
                    byte[] classfileBuffer) {

                // Experiment affects only the example's target class.
                if (!"ExampleApp".equals(className)
                        || classBeingRedefined != null) {
                    return null;
                }

                try {
                    var api = ClassFile.of();
                    var model = api.parse(classfileBuffer);
                    return api.transformClass(
                            model,
                            ClassTransform.dropping(
                                    e -> e instanceof SourceFileAttribute)
                    );
                } catch (RuntimeException failure) {
                    System.err.println("Transform failed: " + failure);
                    return null;
                }
            }
        });
    }
}
```

This agent strips the `SourceFile` attribute from `ExampleApp` **during loading**, solely to observe the hook working. It returns `null` for other classes and for redefinition/retransformation. Production code needs telemetry, error handling, accurate package/module/loader filtering, risk policies, and bytecode verification **before releasing the agent**.

To run the example, prepare `agent.mf` with the following contents (the trailing blank line is required for manifests):

```text
Manifest-Version: 1.0
Premain-Class: SourceStripAgent

```

Compile on JDK 24+; package all classes into an agent JAR for this **experiment**:

```bash
javac --release 24 -d classes SourceStripAgent.java ExampleApp.java
jar --create --file source-agent.jar --manifest agent.mf -C classes .
java -javaagent:source-agent.jar -cp classes ExampleApp
```

The application still prints `42`. Real products should **package the agent separately** with only its required dependencies, avoiding bundling application classes inside the agent JAR without reason. Check manifest entries, module access permissions, bytecode versions, agent class resolution, and loading of helper libraries on the appropriate class loader.

**Why doesn't the agent example call `verify()` inside the callback?** In an agent environment, the default resolver may attempt to load classes via the system class loader, causing errors or loading cycles. Bytecode verification belongs in **CI/offline** checks; if verifying inside a transformer, use a resolver that avoids unwanted class loading and perform only latency-evaluated checks. The JVM also performs verification when actually defining the class.

## 8. Retransformation, Redefinition, and Validity of Live Classes

For an already-loaded class, `Instrumentation.retransformClasses(...)` asks the JVM to re-run the transformer pipeline; `Instrumentation.redefineClasses(...)` supplies new definitions for a set of classes. You must check:

- `instrumentation.isRetransformClassesSupported()` and agent manifest capabilities (e.g., `Can-Retransform-Classes: true`) before using retransformation.
- `instrumentation.isModifiableClass(targetClass)` before requesting changes to a specific class.
- What modifications are allowed on loaded classes per the instrumentation spec and actual JVM/vendor; notably, **structural changes are restricted**, such as adding/removing fields or methods, or changing the superclass.
- Differences between original bytecode, bytecode from non-retransform-capable transformers, and current bytecode; do not assume every callback receives raw bytes from the original JAR.
- Error-handling policy when a class has already been instrumented by another agent, or when a new agent attaches to a running process.

When adding new fields or methods is required, it often must happen **before the class is defined**, or through separate auxiliary mechanisms, rather than trying to retransform a loaded class. Never test redefinition casually on a live production JVM outside recoverable environments.

### 8.1. A Good Tool Must Avoid Uncontrolled Repeated Transformations

Suppose a transformer inserts a logging call at the start of a method every time it runs: if another agent later triggers retransformation, the tool's logic must distinguish original classes from already-instrumented ones to avoid inadvertently inserting 2, 3, or 4 duplicate log calls. You can use a custom marker/version in metadata or check for an existing instruction pattern, while ensuring that metadata is not stripped by subsequent transforms.

**Idempotency** must be tested across load, redefine, and retransform events; passing tests with a single agent does not prove a pipeline is safe when multiple agents operate together.

## 9. Comparing the Class-File API with ASM and Byte Buddy

There is no need to replace every working bytecode library merely because the JDK now offers a standard API. Choose based on Java baseline, tool goals, and transformation depth.

| Criterion | JDK 24+ Class-File API | ASM | Byte Buddy |
|---|---|---|---|
| Primary scope | Parse, generate, and transform class files via the JDK's public API. | Manipulate class files at instruction/visitor/tree level; flexible for deep transforms. | Create proxies/agents and high-level instrumentation; abstracts away bytecode details. |
| Extra dependencies | No external bytecode library needed if runtime and compiler are JDK 24+. | Requires an ASM artifact version supporting the target class version. | Requires Byte Buddy / Byte Buddy Agent artifacts and their dependencies. |
| Baseline support older than JDK 24 | **Does not run directly** on JDK 17/21 because Class-File API packages do not exist. | Suitable when supporting multiple baselines depending on chosen ASM version. | Suitable for multi-baseline agents/frameworks when using a version compatible with target JVMs. |
| `java.lang.instrument` integration | Write `ClassFileTransformer` manually and connect Class-File API inside callback. | Wire ASM into transformer manually or via existing framework. | Provides higher-level agent infrastructure, matchers, advice, and redefinition/retransformation. |
| Fine-grained control | Provides models/instructions/transforms; manages stack maps/attributes via options. | Very granular; requires understanding stack maps, labels, visitors, and frame computation. | Faster for common patterns like adding advice or intercepting methods, within framework capabilities. |
| Integration risks | Requires Java 24+ and proper class loader/hierarchy resolver; JDK version governs API. | ASM version must understand major versions and attributes of newer JDKs. | Byte Buddy and underlying libraries must support the JDK, JVM vendor, and agent model. |
| Good fit for | New internal tools on JDK 25/27, class audit tools, straightforward verifiable transforms. | Tools needing complex instruction rewriting or compiling/running on older JDKs. | Agents/APMs, mocking, proxies, or frameworks needing rapid instrumentation and long-term maintenance. |

**Implementation recommendations:**

- For **new** tools running strictly on JDK 24+ that do not need framework abstractions: try the Class-File API first. It is standardized, built into `java.base`, and evolves alongside the class-file format.
- For products still required to run on **JDK 17/21**: do not directly depend on `java.lang.classfile` on the shared execution path; continue using libraries supporting those baselines or isolate a module running on newer JDKs.
- For systems already using **ASM/Byte Buddy stably**: prioritize upgrading to compatible library versions and running regression tests before considering a full migration. You can still use the Class-File API to **audit outputs** even when another library generates the bytecode.
- When combining multiple tools, exchange **`byte[]` class-file bytes**: Library A transforms, Class-File API verifies, agent returns bytes to the JVM. Do not assume internal models of ASM, Byte Buddy, and the Class-File API interoperate directly.

Never attempt to extract JDK 24 APIs from internal modules to "backport" them to JDK 17: that is not a supported JDK contract. Similarly, do not rely on the ASM shaded inside `jdk.internal.org.objectweb.asm`; that is an internal package with no public compatibility guarantee.

### 9.1. Checking JDK and Library Compatibility

When upgrading to Java 27, check the release notes of your ASM/Byte Buddy version to verify support for class-file major version 71, constructor bytecode, type annotations, records/sealed classes, stack maps, and new attributes. Do not assume "library runs on JVM 27" means "library can read/modify every class compiled for Java 27."

Byte Buddy/ASM projects may provide bridges to the Class-File API; if using a bridge, check the **exact bridge version and supported JDK range** in the release notes. The existence of a bridge does not automatically guarantee semantics-preserving rewrites for all bytecode shapes.

## 10. Bytecode Verification in CI: A Multi-Layer Pipeline

### 10.1. Recommended Workflow for Build Tools or Agents

```mermaid
flowchart TD
  A["Compile with target --release"] --> B["Collect pre-transform .class/JAR"]
  B --> C["Analyze model + ClassFile.verify"]
  C --> D{"No errors?"}
  D -->|"No"| X["Fail build, save diagnostics"]
  D -->|"Yes"| E["Transform offline"]
  E --> F["Verify output + check invariants"]
  F --> G{"Pass?"}
  G -->|"No"| X
  G -->|"Yes"| H["Load and run on target JVM"]
  H --> I["Tests with agent + other libraries"]
  I --> J["Measure performance, confirm rollback"]
```

| Step | Specific Checks | Evidence to Retain |
|---|---|---|
| **1. Baseline** | `java --version`, `javac --version`, `javac --release N`; identify runtime/vendor. | Version, class-file major, dependency/agent list. |
| **2. Format** | Parse all selected classes; handle lazy-parsing and class-version errors. | Class names, versions, exceptions/failing file counts. |
| **3. Verifier** | Run `ClassFile.verify` with an appropriate hierarchy resolver. | List of `VerifyError`s, class/method names, diagnostic info. |
| **4. Transform output** | Compare structure, descriptors, fields, flags, annotations, instruction patterns, stack maps. | Semantic/metadata diff report, rationale for changes. |
| **5. Real JVM** | Load and execute classes on every supported runtime. | Test outcomes and any `VerifyError`/`LinkageError`/`NoSuchMethodError`/... |
| **6. Agent** | Test startup `-javaagent`, classloaders, module path, multiple agents, and retransformation if supported. | Logs, class counts, load paths, agent errors, post-instrumentation results. |
| **7. Resilience** | Benchmark throughput, cold start, heap, p95/p99, concurrent class-loading pressure. | Before/after metrics, acceptance thresholds, rollback plan. |
| **8. Packaging** | Inspect manifest, classpath/module path, shaded JARs, multi-release JARs, `jlink` runtime images. | Exact deployment-environment artifact, included module list. |

### 10.2. Do Not Substitute Verification for Product Testing

An agent adding `Metrics.increment()` to every method can produce completely valid bytecode and still:

- Cause recursion if `Metrics.increment()` itself gets instrumented.
- Alter exception ordering/side effects or leak sensitive data in telemetry.
- Increase latency due to I/O/logging on hot paths.
- Force a class loader to load a dependency missing from the module graph.
- Invalidate AOT/class-data-sharing caches or raise startup costs in specific JVM environments.
- Conflict with another agent injecting advice into the same method.

Hence, even after the verifier reports PASS, behavioral tests, benchmarks, and compatibility tests alongside virtual threads, AOT, observability, or security libraries remain necessary.

## 11. Safe Practices When Analyzing Untrusted Class Files

- Read JARs/class files only from authorized sources and verify integrity/signatures if required by distribution workflows; check versions, sizes, and entry counts before unpacking.
- Never load a `Class<?>` just to get names/methods when the goal is reading static metadata. Use `ClassFile.parse` and `ClassModel`; loading untrusted code requires an isolated environment.
- Bound total bytes read and file counts: the Class-File API is not an automatic zip-bomb defense or resource quota system.
- Keep **original bytecode** and provenance info when rollback may be needed; avoid overwriting production artifacts before tests finish.
- Never allow remote clients to instruct an agent to transform arbitrary classes; restrict class/module/loader policies, validate inputs, and authenticate agent configuration.
- Evaluate logging bytecode carefully because it can expose internal logic, string literals, symbols, or business code.

For production agents, processing inside `transform` sits directly on the class-definition critical path. Heavy analysis, network calls, or filesystem access in the callback can significantly inflate startup latency. Offload deep analysis to **offline/CI** or bounded checks rather than running it synchronously on every loaded class.

## 12. Decision Scenarios

### Scenario A — Auditing JARs Produced by a Code Generator

**Requirement:** A code generator emits hundreds of serializer classes. The system runs exclusively on Java 25+.  
**Approach:** Use the Class-File API to read/generate classes and run `verify` on all outputs; inspect method descriptors and annotations; then run integration tests on the target JVM. Prefer the JDK tool to minimize dependencies if framework features are unnecessary.

### Scenario B — Java Agent Measuring Application Latency on Java 17 and 27

**Requirement:** An APM agent must support multiple baselines.  
**Approach:** Keep a compatible ASM/Byte Buddy version on the execution path supporting Java 17; use JVM/JDK 27 to validate agent output with `ClassFile.verify` and dedicated integration tests. Never ship `java.lang.classfile.*` types directly in artifacts required to run on JVM 17.

### Scenario C — Agent Instruments Code but Some Modules Fail to Load

**Symptom:** `verify` fails when inheritance hierarchy is needed, or instrumentation causes `LinkageError`.  
**Approach:** Inspect the actual modules/loaders, prevent the default hierarchy resolver from loading classes inside callbacks, restrict target classes, verify helper classes are visible from target loaders, and run agent startup plus dependency isolation tests.

### Scenario D — Bytecode Is Valid Yet Fails After Upgrading JDK

**Symptom:** Verifier PASSES, but runtime hits missing methods or wrong results.  
**Approach:** Inspect release target, API availability on the JVM, linkage, and method descriptors; compare `javap -v` before/after and examine instruction blocks; write behavior-driven integration tests. Semantic bugs are rarely caught by the verifier.

## 13. Quick Error Diagnostics Table

| Symptom | Likely Cause | Verification Step |
|---|---|---|
| `UnsupportedClassVersionError` | Target JVM is older than the class major version, or preview class mismatches the running JDK. | Inspect `major/minor` via `ClassModel` or `javap -v`; check `java --version` and target. |
| `ClassFormatError` | Malformed class-file structure or attribute format. | Parse/verify input and output bytes; inspect transformation and constant pool. |
| `VerifyError` | Invalid operand stack, locals, control flow, or frame/typing. | Inspect stack maps, labels, handlers, class hierarchy, and `ClassFile.verify`. |
| `NoClassDefFoundError` or `NoSuchMethodError` | Mismatched dependencies, class loaders, or linkage, even when bytecode verifies cleanly. | Run integration tests with real classpath/module path; inspect descriptors and dependency tree. |
| Agent does not run | Missing `Premain-Class` in manifest, broken JAR, or JVM cannot find agent. | Check manifest, `-javaagent` startup flag, permissions, and logs. |
| Transformer runs but changes nothing | Returns `null` or filters `className` (internal name) incorrectly. | Log permitted class/module/loader, check filter conditions and callback. |
| Agent triggers recursion/linkage error | Instruments itself or loads helper classes while the same class is being defined. | Restrict target classes, isolate helpers, minimize runtime work in callbacks. |
| Errors occur only on plugin/application servers | Default resolver cannot see classes across custom class loaders. | Configure `ClassHierarchyResolverOption` appropriately; check module graph and loaders. |
| Bytecode works on startup but retransformation fails | Disallowed structural changes to loaded classes or missing capability. | Check `isRetransformClassesSupported`, manifest, and redefinition limits. |
| Transform loses annotations/debug/metadata | Attribute processing/mapper or drop filter accidentally omits info. | Compare `javap -v` and reflection/framework tests; preserve needed metadata. |
| Multi-release JAR works on one JDK, fails on another | Runtime selects a different versioned entry. | Audit each entry and test on every target runtime. |
| Slow startup when agent is enabled | Callback processes too many classes, performs expensive computation, or triggers extra class loading. | Profile transform time; benchmark startup/AOT/CDS with and without the agent. |

## 14. Hands-On Exercises

**Exercise 1 — Read and verify:** Create `ClassAudit.java` and `ExampleApp.java` as in Section 3, compile with JDK 24+ using `--release 24`. Record the class name, major/minor version, and method count. Explain why `ClassAudit` does not need to load `ExampleApp` via reflection.

**Exercise 2 — Before/after bytecode:** Run `StripSource.java`, inspect `javap -v` output on both artifacts. Examine the `SourceFile` attribute and compare the `plusOne` method. Explain why checking file size or comparing raw bytes alone is insufficient.

**Exercise 3 — Instrumentation:** Using `SourceStripAgent` and `agent.mf`, run `-javaagent` to confirm the program prints `42`. Replace `"ExampleApp".equals(className)` with an unmatched name and observe the agent returning `null`, leaving the class unaffected.

**Exercise 4 — Runtime compatibility:** Compile a class with `--release 27` on JDK 27, then try running it in a Java 24 test environment. Predict the version error; explain why having the Class-File API since Java 24 does not enable JVM 24 to run class files targeting 27.

**Exercise 5 — Technology choice:** One team must write a Java agent supporting both JDK 17 and 27; another team only needs a class inventory tool on JDK 25 LTS. Recommend Class-File API/ASM/Byte Buddy for each team, along with a test plan and version-dependency risks.

## 15. Applying on Current JDKs

The Class-File API is a public, stable choice for **parsing, generating, and transforming bytecode on JDK 24+**. The API helps tools inspect methods, attributes, class versions, and run verification checks, yet ensuring an application runs properly on the JVM still requires linkage tests, behavioral testing, compatible class-loader environments, and multi-agent evaluation when instrumenting.

If a new tool only targets supported JDKs from Java 24 onward, consider the Class-File API directly. If systems must still support JDK 17/21 or already maintain solid ASM/Byte Buddy tooling, continuing with updated libraries remains reasonable. In all cases, use the **actual deployment JDK** to verify class files rather than relying on internal JDK packages or outdated preview guides.

## 16. Official References

1. [OpenJDK — JEP 484: Class-File API](https://openjdk.org/jeps/484) — standard feature since JDK 24, design motivation, and read/write model.
2. [Java SE 24 — `java.lang.classfile` package](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/package-summary.html) — models, parsing, traversal, and transformation.
3. [Java SE 24 — `ClassFile`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFile.html) — `parse`, `verify`, `transformClass` overloads, and options.
4. [Java SE 27 — `ClassFile`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html) — reference for current API status.
5. [Java SE 24 — `ClassTransform`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassTransform.html) — `dropping`, `transformingMethods`, and `ACCEPT_ALL`.
6. [Java SE 24 — `StackMapsOption`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFile.StackMapsOption.html) — defaults and stack-map generation rules.
7. [Java SE 24 — `ClassHierarchyResolverOption`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFile.ClassHierarchyResolverOption.html) — warning about the default resolver and class loaders.
8. [Java SE 24 — `AttributesProcessingOption`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFile.AttributesProcessingOption.html) — handling unstable attributes after transformation.
9. [Java SE 27 — `ClassFileTransformer`](https://docs.oracle.com/en/java/javase/27/docs/api/java.instrument/java/lang/instrument/ClassFileTransformer.html) — callback, chaining, class loader parameter, and `null` return rule.
10. [Java SE 27 — `Instrumentation`](https://docs.oracle.com/en/java/javase/27/docs/api/java.instrument/java/lang/instrument/Instrumentation.html) — retransform/redefine support and limits.
11. [Java SE 27 — `java.lang.instrument` package](https://docs.oracle.com/en/java/javase/27/docs/api/java.instrument/java/lang/instrument/package-summary.html) — agent startup and manifest requirements.
12. [Oracle JDK 27 — `javap` command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javap.html) — disassembling and reading class-file metadata.
13. [Byte Buddy — Release Notes](https://github.com/raphw/byte-buddy/blob/master/release-notes.md) — reference for ASM integration status, Class-File API bridge, and Java version support of the library in use.
14. [ASM — Documentation](https://asm.ow2.io/) — selecting an ASM version matching the target class-file version.

> **Lesson scope note:** The code snippets are presented for learning and applying in projects on supported JDKs. Bytecode tools and agents require dedicated testing on real JVMs/runtimes; this STEP 4 lesson is not the output of a STEP 6 domain Content QA pass.
