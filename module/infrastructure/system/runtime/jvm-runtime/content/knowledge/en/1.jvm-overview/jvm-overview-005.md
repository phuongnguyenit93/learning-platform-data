# Distinguishing the JVM Specification from HotSpot and Other JVMs

The Java Virtual Machine (JVM) is often spoken of as if it were a single product. In reality, the **JVM Specification** describes an abstract computer and the rules an execution environment must follow; **HotSpot**, **Eclipse OpenJ9**, and other runtimes are concrete programs implementing those rules. They may use different garbage collection algorithms, JIT compilers, memory layouts, and diagnostic tools, while still preserving the behavior mandated by the specification.

Distinguishing these two concepts helps you read technical documentation more accurately, select the right runtime, and avoid depending on a detail specific to one vendor. A Java application can run across multiple JVMs if its bytecode, libraries, and resource usage are compatible with those runtimes.

## 1. Four Conceptual Layers to Distinguish

When discussing Java, distinguish the language, virtual machine specification, JVM implementation, and JDK distribution.

| Concept | Role | Examples of what is specified or provided |
|---|---|---|
| Java Language Specification (JLS) | Defines the Java language and semantics of Java programs. | Syntax, data types, expressions, control flow, class rules, and the Java Memory Model. |
| Java Virtual Machine Specification (JVMS) | Defines the class file format and behavior of the abstract virtual machine. | Bytecode, runtime data types, runtime data areas, class loading/linking/initialization, method invocation, and exception handling. |
| Java SE API Specification | Defines the standard libraries and APIs that applications can call. | `java.lang`, collections, I/O, networking, concurrency, management, and other platform APIs. |
| JVM implementation and JDK distribution | Provides the concrete runtime executable along with libraries, tools, and native components. | HotSpot or OpenJ9, specific GCs, JIT, launcher, `javac`, diagnostic tools, and packaging. |

The JLS, JVMS, and Java SE API Specification complement one another. For instance, `synchronized` in source code is governed by language rules and the Java Memory Model; the compiler translates that code into bytecode; the JVM executes the bytecode per the JVMS; and library classes are supplied by the corresponding runtime.

```mermaid
flowchart TD
    A[Java source code] --> B[JLS: language semantics]
    B --> C[Compiler produces class files]
    C --> D[JVMS: class files and VM behavior]
    E[Java SE API Specification] --> F[Runtime standard library]
    D --> G[JVM implementation]
    F --> G
    G --> H[HotSpot, OpenJ9, or compatible runtime]
    H --> I[Operating system and hardware]
```

This diagram illustrates conceptual layers of responsibility. A JDK distribution typically bundles the launcher, JVM implementation, Java libraries, and development tools; therefore, a JDK product name is not necessarily the name of a separate JVM implementation.

## 2. What Does the JVM Specification Mandate?

The JVMS describes an abstract virtual machine clearly enough that independent implementations can run the same bytecode format with compatible behavior. The specification focuses on what a program can observe when interacting with the virtual machine.

### 2.1 Class File Format and Bytecode Instruction Set

The Java compiler normally produces `.class` files. The JVMS specifies the structure of a class file, including format version, constant pool, class metadata, fields, methods, attributes, and bytecode instructions.

The JVMS also defines the meaning of bytecode instructions such as:

- `iload`, `istore`: read and write `int` local variables.
- `getfield`, `putfield`: read and write object fields.
- `invokevirtual`, `invokestatic`, `invokeinterface`: invoke methods via their respective dispatch mechanisms.
- `new`, `checkcast`, `instanceof`: instantiate objects or perform type checks.
- `athrow`: throw an exception.

A JVM implementation may interpret these instructions, compile them into machine code, or combine multiple techniques. Regardless of the approach, observable outcomes must conform to the specified bytecode semantics.

### 2.2 Runtime Data Areas at an Abstract Level

The JVMS describes the data areas required by an executing program. Some areas are shared across threads, while others belong to individual threads:

| Data area per JVMS | Scope | Purpose |
|---|---|---|
| Heap | Shared across threads | Allocates objects and arrays. |
| Method area | Shared across threads | Stores per-class structures such as metadata, method code, and runtime constant pool in the abstract model. |
| Runtime constant pool | Per class or interface | Stores constants and symbolic references used in the class file and at runtime. |
| JVM stack | Private to each thread | Stores frames for method calls, containing local variables, operand stack, and execution support data. |
| PC register | Private to each thread | Tracks the currently executing bytecode instruction position per the JVM model. |
| Native method stack | Per thread, depending on JVM support | Supports native method execution. |

These areas form a **logical model**, not a mandatory blueprint for physical byte layout in memory. For example, the JVMS defines the concept of a method area but does not require an implementation to place all corresponding data into one contiguous region with that exact name. HotSpot typically uses Metaspace for class metadata; exact naming and management belong to the implementation.

Similarly, the heap is the logical area holding objects, yet the JVMS does not mandate a specific object header format, dictate individual field addresses, or require splitting the heap into generations.

### 2.3 Class Loading, Linking, and Initialization

The JVMS specifies the major steps of the class lifecycle:

1. **Loading:** locates the binary representation of a class and creates the corresponding `Class` object in the runtime.
2. **Linking:** verifies bytecode (verification), prepares necessary structures (preparation), and resolves symbolic references (resolution). Resolution may happen eagerly or lazily until needed, within boundaries allowed by the specification.
3. **Initialization:** executes class initialization code, including setting `static` fields and running `static` blocks via the class initialization method `<clinit>`.

These rules give applications consistent behavior when accessing classes, fields, and methods. However, class lookup algorithms, cache structures, linking optimizations, and exact timing of certain internal tasks can differ.

### 2.4 Execution Semantics and Inter-Thread Interaction

The JVMS specifies how bytecode operates on frames, operand stacks, objects, method calls, and exceptions. The JLS specifies the Java Memory Model (JMM), including *happens-before* relationships, effects of `volatile`, monitors, and visibility rules across threads.

For example, if one thread writes to a `volatile` variable and another thread reads that value under a JMM-defined relationship, the program must observe the corresponding behavior. A JVM may use memory barriers, atomic instructions, locks, or other optimizations to uphold this contract. The specific machine instructions used are not part of the application contract.

## 3. The Specification Does Not Mandate a Single Internal Algorithm

The specification defines observable results and constraints. It leaves design space for implementations to adapt to hardware, operating systems, performance goals, and resource constraints.

| Topic | What the specification requires or describes | What implementations may choose |
|---|---|---|
| Bytecode execution | Semantics of each instruction and valid execution outcomes. | Interpreter, JIT, optimizations, or hybrid execution modes. |
| Garbage collection | Unreachable objects may be reclaimed; APIs and reference rules must still be respected. | GC algorithms, collection cycles, memory partitioning, pause strategies, and concurrency level. |
| Object layout | Behavior of field access, array access, references, and synchronization. | Object headers, alignment, compressed references, physical field ordering, and allocation schemes. |
| Thread management | Synchronization behavior and memory relationships per JMM/JVMS. | Mapping Java threads to OS threads, scheduling mechanisms, and monitor implementations. |
| Compilation | Bytecode must preserve program semantics. | Optimization levels, profiling, compilation thresholds, inlining, and deoptimization. |
| Class management | Loading, linking, initialization, and class access rules. | Metadata structures, caches, class unloading, and spec-compliant internal optimizations. |
| Diagnostics | Standard APIs exposed per the corresponding API specifications. | GC log formats, dump tools, flag names, management interfaces, and vendor-specific tooling. |

An important example is GC. Java does not guarantee an object will be reclaimed immediately once no variable points to it directly. Collection timing depends on the runtime. Applications can request GC via `System.gc()`, though this is a hint and not a guarantee that a specific collection cycle will run immediately.

Another example is performance. The specification does not mandate that a method must finish within a fixed number of microseconds or that GC pauses must not exceed a given millisecond threshold. Those targets depend on runtime selection, configuration, hardware, and application workload.

## 4. HotSpot Is One Implementation of the JVM

**HotSpot** is a widely used JVM implementation across the OpenJDK and Oracle JDK ecosystems. Many different JDK distributions package HotSpot builds. They may vary in patches, release schedules, platform support, or bundled tools while sharing the HotSpot family.

Common characteristics of HotSpot include:

- An interpreter to execute bytecode alongside tiered JIT compilation. In common tiered compilation setups, C1 and C2 can participate at different optimization levels.
- Multiple garbage collectors, such as Serial, Parallel, G1, ZGC, or Shenandoah depending on version, platform, and build.
- Implementation concepts like Metaspace, code cache, safepoints, compressed ordinary object pointers (Compressed Oops), and `-XX` flags.
- Familiar diagnostic tools and mechanisms in the HotSpot ecosystem, such as `jcmd`, `jstack`, unified logging, and Java Flight Recorder in supported builds.

Details such as `-XX` flag names, object header layout, or default GC selection can change across versions, architectures, and configurations. Do not treat a HotSpot option as part of the JVMS or assume every JVM recognizes that option.

## 5. Other Implementations and Runtimes

### 5.1 Eclipse OpenJ9

**Eclipse OpenJ9** is an independent JVM implementation, not a rebranded HotSpot. It executes Java bytecode per the relevant specifications while having its own internal architecture, JIT, GC, options, and diagnostic tools.

Capabilities frequently noted in OpenJ9 include:

- JIT and AOT (Ahead-of-Time) compilation to reduce compilation cost across subsequent runs or suitable scenarios.
- Shared Classes Cache to share processed class data across processes.
- Distinct GC policies with dedicated names and goals, such as `gencon`, `balanced`, or `optthruput`, depending on version and configuration.
- Its own dump and verbose logging systems, with options such as `-Xdump` or `-Xverbosegclog` in supported releases.

Therefore, a GC configuration command written for HotSpot may be invalid on OpenJ9. When switching runtimes, read the documentation for that exact OpenJ9 version and map operational goals (throughput, latency, footprint) to the policies that runtime provides.

### 5.2 GraalVM and Native Image

GraalVM should be understood in two distinct modes:

**GraalVM JDK** provides a HotSpot-based Java runtime in mainstream distributions while optionally integrating the Graal compiler for JIT compilation. When running in standard JVM mode, the application still runs inside a JVM and adheres to the corresponding Java specifications.

**GraalVM Native Image** analyzes the application and libraries at build time to produce a native executable. This executable runs on Native Image's supporting runtime (SubstrateVM), with a startup model and resource management distinct from a traditional HotSpot process. Certain capabilities depend on reachability analysis, build-time configuration, and Native Image version support.

Thus, not all GraalVM products should be called a JVM implementation completely independent of HotSpot. Identify whether you are referring to GraalVM JDK running on HotSpot or an executable built with Native Image.

### 5.3 JDK Distribution Does Not Equal JVM Implementation

Names like Oracle JDK, Eclipse Temurin, Amazon Corretto, or Microsoft Build of OpenJDK typically denote a JDK distribution. Many of these distributions use HotSpot as their JVM implementation. Differences may lie in build pipelines, patches, support lifecycles, certifications, tooling, and update policies.

When comparing two products, inspect `java.vm.name`, `java.vm.vendor`, and VM version instead of inferring virtual machine architecture solely from the JDK vendor name.

### 5.4 Android Runtime Is Not a JVMS-Compliant JVM

Android Runtime (ART) is often mentioned alongside Java because Android apps can be written in Java or Kotlin. However, ART is not a standard JVM implementation designed to execute class files directly under the JVMS. The Android toolchain transforms code into DEX format, and ART executes that format using its own mechanisms.

Consequently, Java language knowledge or familiarity with some APIs helps in Android development, yet you cannot assume runtime behavior, tooling, or bytecode on Android works identically to HotSpot/OpenJ9.

## 6. Why Can the Same Application Run on Multiple JVMs?

A typical Java application is compiled into class files. If the class files use a format version supported by the runtime, relying strictly on bytecode does not require the application to know which interpreter or JIT the runtime uses. When an application depends solely on Java semantics and supplied APIs, multiple JVMs can execute the same program.

Still, actual portability depends on additional factors:

1. **Class file version:** the runtime must support the class file version produced by the compiler. Otherwise, the application may encounter `UnsupportedClassVersionError`.
2. **Available APIs:** the runtime must supply the classes and methods the application links against. Compatible bytecode does not automatically guarantee an older Java version contains every newer API.
3. **Modules and library dependencies:** module path, class path, service providers, native libraries, and packaging configuration must align.
4. **JVM options:** flags specific to HotSpot or OpenJ9 must be replaced with equivalent configuration when switching runtimes.
5. **Unspecified behaviors:** the application might inadvertently rely on GC timing, thread scheduling order, object layout, internal APIs, or a runtime-specific bug.
6. **Native platform:** JNI libraries must match the OS, CPU architecture, and process ABI.

When using `javac` from JDK 9 onward, the `--release` option helps compile targeting the language level, class file version, and standard API set of a target Java release:

```bash
# Compile code targeting Java 17 APIs and bytecode
javac --release 17 -d out src/com/example/Main.java

# Run on a Java 17-compatible runtime
java -cp out com.example.Main
```

`--release` assists compatibility checks at compile time. It does not replace testing on the actual runtime, native libraries, modules, and deployment configuration.

## 7. Inspecting the Running JVM

Do not rely solely on the `java` binary name in PATH. You can record VM details directly inside the program:

```java
public class RuntimeInfo {
    public static void main(String[] args) {
        String[] properties = {
            "java.version",
            "java.runtime.version",
            "java.vm.name",
            "java.vm.vendor",
            "java.vm.version",
            "os.name",
            "os.arch"
        };

        for (String key : properties) {
            System.out.printf("%s = %s%n", key, System.getProperty(key));
        }

        Runtime runtime = Runtime.getRuntime();
        System.out.println("available processors = " + runtime.availableProcessors());
        System.out.println("max heap = " + runtime.maxMemory());
        System.out.println("total heap = " + runtime.totalMemory());
        System.out.println("free heap = " + runtime.freeMemory());
    }
}
```

These values describe the current runtime and environment. `java.vm.name`, `java.vm.vendor`, and `java.vm.version` help identify the VM; `Runtime.maxMemory()` reports the heap limit reported by the JVM, not the total process memory limit.

You can also retrieve the GC names exposed by the runtime via the standard management API:

```java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;

public class GcInfo {
    public static void main(String[] args) {
        for (GarbageCollectorMXBean gc : ManagementFactory.getGarbageCollectorMXBeans()) {
            System.out.printf("GC=%s, collections=%d, time=%d ms%n",
                    gc.getName(), gc.getCollectionCount(), gc.getCollectionTime());
        }
    }
}
```

GC names and counters can differ between runtimes. A value of `-1` can indicate an unsupported or undefined counter. The management API provides a degree of standardized visibility; it does not make GC names, algorithms, or all metrics uniform across vendors.

## 8. Migrating Applications Between HotSpot and Other JVMs

When migrating an application from HotSpot to OpenJ9 or another runtime, start by identifying the assumptions the application relies on.

| Check | Question to answer | Action |
|---|---|---|
| Runtime identification | What are the active VM name, vendor, and version? | Record `java -version` and VM system properties. |
| Startup flags | Are there vendor-specific `-XX`, `-X`, or GC options? | Consult the exact runtime docs; replace with equivalent options or remove if unneeded. |
| Memory | How are heap, stacks, direct buffers, and native memory bounded? | Re-budget memory according to the target runtime's model and accounting. |
| GC and latency | Does the app prioritize throughput or low pause latency? | Choose an appropriate GC policy and benchmark under representative load. |
| Diagnostics | Does the current workflow rely on JFR, `jcmd`, `jmap`, or specific GC logs? | Verify tool availability on the target runtime and standardize data collection. |
| Native libraries | Are JNI or native agents present? | Check ABI, architecture, dependent libraries, and runtime support. |
| Internal APIs | Are `sun.*`, `jdk.internal.*`, deep reflection, or `Unsafe` used? | Prefer standard APIs; verify module access permissions and support status. |

Do not choose a JVM based on a single benchmark result. Performance depends on runtime version, GC configuration, heap size, thread count, warm-up, workload, hardware, and measurement methodology. A meaningful evaluation keeps environments comparable, runs multiple iterations, measures throughput, latency, and footprint, and verifies output correctness.

## 9. Example: Same Source Code, Different Options and Tools

Suppose an application is deployed using a HotSpot command:

```bash
java -Xms512m -Xmx2g -XX:+UseG1GC \
  -Xlog:gc*:file=gc.log:time,uptime,level,tags \
  -jar service.jar
```

The command above combines heap, GC, and unified logging options from the HotSpot/OpenJDK ecosystem. When migrating to OpenJ9, do not copy `-XX` and `-Xlog` flags verbatim expecting identical behavior. Identify the intent of each flag—such as heap bounds, GC selection, or logging—and configure it using options supported by OpenJ9.

A sound migration process is:

1. Run `java -version` and `RuntimeInfo` to confirm the exact target VM.
2. Group existing flags by category: heap, GC, logging, JIT, modules, and system properties.
3. Consult the target runtime version's documentation to pick corresponding flags.
4. Run functional test suites and load tests on the target runtime.
5. Collect GC logs, thread dumps, heap dumps, or JFR using tools supported by the target runtime.
6. Compare metrics under identical test conditions before finalizing deployment configuration.

If an application runs accurately on both runtimes yet differs in speed or memory footprint, that alone is not evidence that a runtime violates the specification. First examine configuration, workload, GC, JIT, and measurement methodology.

## 10. Principles for Writing Portable Applications

- Rely on JLS, JVMS, and Java SE API semantics; avoid depending on internal memory layouts.
- Do not assume a specific GC, exact GC timing, or thread scheduling order.
- Avoid internal JDK APIs whenever standard APIs provide an alternative.
- Never embed vendor-specific JVM flags into shared scripts without checking the active runtime.
- Control target class file versions and APIs via proper build configuration, such as `javac --release`.
- Test on the actual supported JVMs, especially when using JNI, agents, reflection, or deeply runtime-coupled libraries.
- Separate configuration per environment/runtime and record VM name, vendor, version, and critical flags in operations.

## 11. Points to Remember

- The JVMS is a contract for class files and abstract virtual machine behavior; HotSpot and OpenJ9 are concrete programs implementing that contract.
- The JLS defines the Java language and Java Memory Model; the Java SE API Specification defines standard libraries. Do not conflate them all into the JVMS.
- The specification describes runtime data areas and bytecode semantics, without mandating a specific object layout, GC algorithm, JIT compiler, or thread mapping scheme.
- HotSpot has its own tools, flags, and subsystems. OpenJ9 has its own JIT/GC architecture and tools. GraalVM JDK typically runs on HotSpot with the Graal compiler; Native Image is a separate build and runtime model.
- A JDK distribution name does not automatically reveal the JVM implementation. Always check VM name, vendor, and version.
- Compatibility requires checking class files, APIs, modules, native libraries, startup flags, and non-specified assumptions.
- Portable applications rest on standard contracts, while performance must be measured on the exact deployment runtime and workload.
