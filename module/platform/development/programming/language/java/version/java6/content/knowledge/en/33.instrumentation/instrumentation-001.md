# Java Agents and the Instrumentation API in Modern Java Observability

## 1. Why do Java agents play a role in observability?

When we need to understand how a Java system is operating, sometimes we cannot, or do not want to, modify all libraries and business components just to measure the duration of every HTTP request, trace a database call, or count loaded classes. A **Java agent** is a mechanism provided by the JVM that allows a tool to execute code when an application starts up or — if the runtime permits — while the application is already running. An agent can **observe class loading** and, within limits accepted by the JVM, **transform the bytecode** of classes.

Common goals include:

- **Tracing**: creating spans for HTTP, database, messaging, and outbound RPC; linking them via context propagation.
- **Metrics**: request counts, errors, latency, and JVM/resource metrics.
- **Profiling/diagnostics**: discovering classes/modules, measuring instrumentation impact, and identifying hotspots or suspect areas.
- **Coverage/testing**: adding recording points when methods or branches are executed.
- **Runtime observability**: observing class loading or attaching telemetry to compiled libraries without directly modifying their source code.

In Java 17+ and Java SE 25, the standard API is **`java.lang.instrument`**, which belongs to the **`java.instrument` module**. An agent's entry point is a **JAR with a valid manifest**, not calling `new Instrumentation()` or a library JAR automatically turned into an agent by the JVM.

**Distinction:** a Java agent is the **deployment mechanism for instrumentation**, whereas observability is the **goal**. Simply attaching `-javaagent` does not guarantee a safe tracing/metrics system; the agent also needs accurate signal collection, bounded overhead, redaction, context propagation, and an appropriate export pipeline.

### Startup flow overview

~~~text
java -javaagent:observe-agent.jar=demo -cp observe-agent.jar ObservedApp
                      |
                      v
         JVM reads agent JAR MANIFEST.MF
               Premain-Class: ObserveAgent
                      |
                      v
      public static premain(String args, Instrumentation inst)
                      |
            inst.addTransformer(transformer)
                      |
                      v
            Application main() begins
                      |
             JVM defines class ObservedTarget
                      |
                      v
        ClassFileTransformer.transform(...) is invoked
                      |
              return null (observation only)
              or return byte[] (transformation)
                      |
                      v
             JVM verifies/defines class
                      |
             Application method is invoked
~~~

Key takeaway: an agent started via `premain` runs **before application `main`**, but that **does not mean all classes in the JVM only start loading after `premain`**. The JVM, the Java platform, and the agent itself may have already loaded some classes beforehand. If you want to process already-loaded classes, you need `retransformClasses` or `redefineClasses` capabilities, and you must check capability/`isModifiableClass` separately.

## 2. When should you use an agent, and when should you choose JFR, JMX, or code instrumentation?

| Need | Typically suitable approach | Limitations |
| --- | --- | --- |
| Auto-instrument popular HTTP/DB libraries | Managed OpenTelemetry Java agent, launched with `-javaagent` | Requires checking versions, overhead, and telemetry policy |
| Collect custom business traces | OpenTelemetry API/SDK or manual library instrumentation | Requires adding code in appropriate places |
| Profile CPU, allocation, GC, locks, and runtime events | Java Flight Recorder (JFR), `jdk.jfr` | Does not automatically generate distributed trace/span semantics |
| View JVM parameters and status | JMX/MXBeans such as `ThreadMXBean`, `MemoryMXBean` | Snapshots/metrics differ from per-request traces |
| Count class loads or selectively transform bytecode | `java.lang.instrument.Instrumentation`, `ClassFileTransformer` | Requires an agent JAR, deployment privileges, and testing across class versions |
| Replace method implementations in already-loaded classes | `retransformClasses`, `redefineClasses` if supported | Structural restrictions, error risks, and impact on active stack frames |
| Export logs/traces/metrics | SDK/exporter/collector | The Instrumentation API **does not export data by itself** |
| Immutable security auditing that must not lose events | Durable audit log/outbox | An agent callback is not a durable queue |

OpenTelemetry currently recommends starting with the Java agent when appropriate to automatically instrument popular libraries; see the official documentation at the end of this article. However, if your goal is only to measure GC or allocation, **JFR can be simpler**, with no need to modify bytecode yourself. For service status/JVM memory, use MXBean/JMX when sufficient. Choose the tool based on the signals you need to collect, not an agent simply because it has runtime intervention privileges.

## 3. The Instrumentation API: role of each method

`Instrumentation` is an interface passed by the JVM to an agent via `premain` or `agentmain`. There is no public constructor for you to instantiate it yourself. Notable methods to learn:

| Method | Responsibility | Limitations to remember |
| --- | --- | --- |
| `addTransformer(transformer)` | Registers a callback for class definitions/redefinitions | By default **does not** have the retransform-capable flag |
| `addTransformer(transformer, canRetransform)` | Registers with permission to participate in retransformation if supported | Only pass `true` when permitted by manifest/runtime |
| `removeTransformer(transformer)` | Unregisters a transformer | An in-flight callback may still finish after removal |
| `isRetransformClassesSupported()` | Checks whether the JVM/agent granted retransform capability | Depends on `Can-Retransform-Classes` in the manifest |
| `retransformClasses(Class<?>...)` | Requests re-running transformation for already-loaded classes | Not every class is modifiable |
| `isRedefineClassesSupported()` | Checks capability to completely replace a class definition | Depends on `Can-Redefine-Classes` and the JVM |
| `redefineClasses(ClassDefinition...)` | Supplies new class bytes to replace the current definition | Structural change restrictions; bytecode must be valid |
| `isModifiableClass(Class<?>)` | Checks whether a specific class can be modified | `true` does not guarantee every transformation will be valid |
| `getAllLoadedClasses()` | Snapshot of loaded `Class` objects | Can be expensive; not a streaming event log |
| `getInitiatedClasses(ClassLoader)` | Classes whose loading was initiated by the loader per contract | Differs from "classes defined by the classloader" |
| `getObjectSize(Object)` | Estimates object storage size | **Shallow approximation**, not retained heap size |
| `appendToBootstrapClassLoaderSearch(JarFile)` | Adds a helper JAR to the bootstrap search path | Classloader boundary; safe helpers only |
| `appendToSystemClassLoaderSearch(JarFile)` | Adds a helper JAR to the system search path | Custom loader configurations may impose restrictions |
| `isModifiableModule(Module)` | Checks whether a module can be modified | Does not imply any module can be opened arbitrarily |
| `redefineModule(...)` | Adds reads/exports/opens/uses/provides at runtime | Very powerful privilege; not an arbitrary bypass mechanism |
| `isNativeMethodPrefixSupported()` | Checks native method prefix capability | Niche capability; not used by default |

### Two categories not to conflate

- **Observation-only transformer:** receives callbacks and metadata, returns **`null`**, and the JVM preserves the original class bytes. Example 1 does exactly this.
- **Bytecode-transforming agent:** produces a **valid `byte[]`** and returns it; the JVM uses the new bytes to define/transform the class. Example 2 uses the **standard Java 24+ Class-File API** to demonstrate an actual bytecode modification.

**Returning `null` does not mean "delete the class" or "return an empty class".** Per the contract, it tells the JVM the transformer **did not modify the bytes**. Returning an empty array or invalid bytecode can cause class loading/retransformation to fail. Never mutate `classfileBuffer` in place; if you want to transform it, create a new byte array.

## 4. Starting an agent: premain, agentmain, and JAR manifest

A Java agent has at least one entry point depending on how it is deployed:

~~~java
public static void premain(String agentArgs, Instrumentation inst)
~~~

is called by the JVM when you specify the agent on the command line with `-javaagent:path/to/agent.jar`.

~~~java
public static void agentmain(String agentArgs, Instrumentation inst)
~~~

is called by the JVM when the agent is loaded **after the JVM has already started** and runtime/permissions allow it. Both have an overload that takes only `String`, but when learning the Instrumentation API, the two-parameter form is the direct choice.

These are **illustrative signatures**, not two methods that must be placed in the same class with empty implementations. An agent can support both, but startup and attach workflows have **different manifests, timing, and policies**.

| Manifest attribute | Scenario | Required? |
| --- | --- | --- |
| `Premain-Class: com.example.ObserveAgent` | Agent JAR used with `-javaagent` at startup | **Yes** |
| `Agent-Class: com.example.ObserveAgent` | Agent loaded at runtime into an already-running JVM | **Yes** for a dynamic agent |
| `Launcher-Agent-Class: ...` | Agent packaged together with an executable application JAR | Only when using this mechanism |
| `Can-Retransform-Classes: true` | Agent requires `retransformClasses` | Must be requested and also supported by the JVM |
| `Can-Redefine-Classes: true` | Agent requires `redefineClasses` | Must be requested and also supported by the JVM |
| `Can-Set-Native-Method-Prefix: true` | Agent requires native method prefixing | Only when genuinely needed |
| `Boot-Class-Path` | Helper code for the bootstrap loader | Should be avoided when not strictly necessary |

Program 1 uses the default package so it runs easily on both Windows and Linux. **Production should use a dedicated package namespace** for the agent, isolate dependencies, specify the fully qualified class name in the manifest, and version the agent JAR.

### Recommended approach for production applications

~~~bash
java -javaagent:/opt/agents/approved-agent.jar -jar application.jar
~~~

This is a **syntax pattern**, without assuming the file exists. Paths and options must fit the environment. An agent is a trusted code component running with the same privileges as the JVM, so **do not load JARs from unknown sources or automatically accept externally submitted plugins**.

A standard Java 17+ runtime includes the `java.instrument` module; compiling code that uses `java.lang.instrument.*` with `javac --release 17` requires no external dependencies. If a deployment uses a custom runtime image (`jlink`) that omitted that module, you must resolve it in the image configuration before running the agent. Do not rely on loading the module afterward once the JVM lacks it.

## 5. Complete Program 1: Java 17+ observation-only startup agent

This lab demonstrates the **Instrumentation API without altering application behavior**. It runs with a standard JDK, requiring no Maven, ASM, Byte Buddy, network, or Attach API. Two source files are compiled together and packaged into a JAR so you can inspect how the JVM invokes `premain`.

**File 1: `ObserveAgent.java`**

~~~java
import java.lang.instrument.ClassFileTransformer;
import java.lang.instrument.Instrumentation;
import java.security.ProtectionDomain;
import java.util.Arrays;
import java.util.concurrent.atomic.AtomicInteger;

public final class ObserveAgent {
    private static volatile Instrumentation instrumentation;
    private static final AtomicInteger loads = new AtomicInteger();
    private static final AtomicInteger retransforms = new AtomicInteger();
    private static volatile ClassFileTransformer transformer;
    private static volatile boolean premainCalled;

    public static void premain(String options, Instrumentation inst) {
        instrumentation = inst;
        premainCalled = true;
        System.out.println("agent option accepted: " + "demo".equals(options));
        transformer = new ClassFileTransformer() {
            @Override
            public byte[] transform(Module module, ClassLoader loader,
                    String className, Class<?> classBeingRedefined,
                    ProtectionDomain protectionDomain, byte[] classfileBuffer) {
                if ("ObservedTarget".equals(className)) {
                    if (classBeingRedefined == null) {
                        loads.incrementAndGet();
                    } else {
                        retransforms.incrementAndGet();
                    }
                }
                return null; // Observation only: no class bytes modified.
            }
        };
        inst.addTransformer(transformer, inst.isRetransformClassesSupported());
    }

    public static boolean started() {
        return premainCalled && instrumentation != null;
    }

    public static int observedLoads() {
        return loads.get();
    }

    public static int observedRetransforms() {
        return retransforms.get();
    }

    public static boolean targetIsLoaded(Class<?> type) {
        return Arrays.asList(instrumentation.getAllLoadedClasses()).contains(type);
    }

    public static boolean modifiable(Class<?> type) {
        return instrumentation.isModifiableClass(type);
    }

    public static boolean shallowPositive(Object object) {
        return instrumentation.getObjectSize(object) > 0L;
    }

    public static boolean requestRetransform(Class<?> type)
            throws java.lang.instrument.UnmodifiableClassException {
        if (!instrumentation.isRetransformClassesSupported()
                || !instrumentation.isModifiableClass(type)) {
            return false;
        }
        instrumentation.retransformClasses(type);
        return true;
    }

    public static boolean remove() {
        return instrumentation.removeTransformer(transformer);
    }
}
~~~

**File 2: `ObservedApp.java`**

~~~java
public final class ObservedApp {
    public static void main(String[] args) throws Exception {
        System.out.println("agent started before main: " + ObserveAgent.started());
        ObservedTarget target = new ObservedTarget();
        System.out.println("target method: " + target.work());
        System.out.println("target class load callbacks: " + ObserveAgent.observedLoads());
        System.out.println("target listed as loaded: "
                + ObserveAgent.targetIsLoaded(ObservedTarget.class));
        System.out.println("target class modifiable: "
                + ObserveAgent.modifiable(ObservedTarget.class));
        System.out.println("shallow object size positive: "
                + ObserveAgent.shallowPositive(target));

        boolean attempted = ObserveAgent.requestRetransform(ObservedTarget.class);
        System.out.println("retransformation requested: " + attempted);
        System.out.println("target retransform callbacks: "
                + ObserveAgent.observedRetransforms());
        System.out.println("target method unchanged: "
                + "DONE".equals(target.work()));
        System.out.println("transformer removed: " + ObserveAgent.remove());
    }
}

final class ObservedTarget {
    String work() {
        return "DONE";
    }
}
~~~

**File 3: `MANIFEST.MF`** — text file with a trailing blank line:

~~~text
Manifest-Version: 1.0
Premain-Class: ObserveAgent
Can-Retransform-Classes: true

~~~

`Can-Retransform-Classes: true` is critical: without it or if the runtime denies the capability, `Instrumentation.isRetransformClassesSupported()` may return `false`. If `Premain-Class` is missing, `-javaagent` cannot find the entry point and JVM startup fails.

### Compiling, packaging the JAR, and running

Run in the directory containing the three files, with JDK 17 or higher:

~~~bash
mkdir out
javac --release 17 -d out ObserveAgent.java ObservedApp.java
jar --create --file observe-agent.jar --manifest MANIFEST.MF -C out .
java -javaagent:observe-agent.jar=demo -cp observe-agent.jar ObservedApp
~~~

These commands also work in modern PowerShell; if the `out` directory already exists, you do not need to recreate it. For a standalone lab, use a dedicated directory to keep artifacts clean. In production, the agent JAR and application JAR are typically **distributed separately**; this example combines both into one JAR so the command is reproducible in fewer steps.

**Exact stdout verified** on **OpenJDK 24.0.2**, compiled with `javac --release 17`:

~~~text
agent option accepted: true
agent started before main: true
target method: DONE
target class load callbacks: 1
target listed as loaded: true
target class modifiable: true
shallow object size positive: true
retransformation requested: true
target retransform callbacks: 1
target method unchanged: true
transformer removed: true
~~~

### Why does each output line appear?

**`agent option accepted: true`:** the JVM passes the string after the equals sign in `-javaagent:observe-agent.jar=demo` to `premain`. It does not automatically parse it into key-value pairs or JSON. Do not put secrets/access tokens in agent options on the command line because they can appear in process listings and logs.

**`agent started before main: true`:** `premain` stored `Instrumentation` and marked initialization before `ObservedApp.main` ran. An agent should not perform blocking I/O or infinite network retries inside `premain` — an error there can prevent the entire application from starting.

**`target class load callbacks: 1`:** the class `ObservedTarget` was defined after the transformer was registered; the callback received `className="ObservedTarget"` and `classBeingRedefined==null`. For a class in an actual package, the name will be in slash-separated form like `com/example/ObservedTarget`, not a dotted class name.

**`target listed as loaded: true`:** `getAllLoadedClasses()` returns a snapshot containing the target class. Using it in a demo is fine; **do not** repeatedly scan all classes on request hot paths due to CPU/memory cost and large amounts of metadata.

**`target class modifiable: true`:** this JVM permits modifying the target class, but even when `true`, **an invalid bytecode transformation will still fail**.

**`shallow object size positive: true`:** `getObjectSize(target)` returns an estimate of the object's storage size. It **does not** include the entire referenced object graph, retained heap size, direct `ByteBuffer`s/native memory, or serialized data size. The exact byte count depends on the JVM, architecture, and object layout, so the demo only checks `> 0` instead of hardcoding a byte count.

**`retransformation requested: true` and `target retransform callbacks: 1`:** the agent has the manifest capability, the JVM supports it, and the target is modifiable. The callback ran a second time with `classBeingRedefined != null`. **Retransform does not mean behavior was modified** — the transformer returned `null`, so `target method unchanged: true`.

**`transformer removed: true`:** the transformer's subscription was removed. Per the Javadoc, a callback that has already started may continue executing after `removeTransformer`, and **removing it does not automatically revert previously transformed class bytes**.

### Scope and portability

The lines `retransformation requested: true` and `target class modifiable: true` are results of the **tested HotSpot runtime**, not universal truth. On a JVM lacking retransform capability, the example may print `false`; if you want a portable test, use capability gating and assert accordingly against the runtime.

This example only observes **one specific class**; it **does not** capture every method call, export traces, write metrics to a monitoring system, enable automatic intervention in JDK classes, or **create remote access**. That is an intentional design choice to understand the `Instrumentation` lifecycle with low risk.

## 6. Reading ClassFileTransformer carefully in Java 17+

A transformer uses the module-aware override:

~~~java
@Override
public byte[] transform(Module module, ClassLoader loader, String className,
        Class<?> classBeingRedefined, ProtectionDomain protectionDomain,
        byte[] classfileBuffer) {
    if (!"com/example/Service".equals(className)) {
        return null;
    }
    // Observe metadata or build a new byte[] if transformation is needed.
    return null;
}
~~~

This is a snippet **inside a class implementing `ClassFileTransformer`**, not a standalone Java file. The six-parameter method was introduced in Java 9 and receives `Module`. `className` uses the **internal form `com/example/Service`**, and can be `null` in certain cases such as hidden classes; do not dereference it without checking. `loader` can be `null` for the bootstrap class loader; do not fabricate a `ClassLoader` to "substitute" for it.

| Parameter | Meaning |
| --- | --- |
| `module` | Module of the class being transformed |
| `loader` | Defining `ClassLoader`, may be `null` for bootstrap |
| `className` | Internal class name, slash-separated, may be `null` |
| `classBeingRedefined` | `null` on initial load; the `Class` if redefining/retransforming |
| `protectionDomain` | `ProtectionDomain` associated with the class (may be `null`) |
| `classfileBuffer` | Input classfile bytes to read/transform, **do not modify in place** |

**Transformers can be invoked concurrently by multiple class-loading threads.** Transformations must be sufficiently thread-safe; avoid shared mutable buffers, uncontrolled recursion, long-held locks, synchronous exporters, and operations that load the very class the transformer is instrumenting. In the example, `AtomicInteger` protects the counters and the callback only performs a name comparison.

### Distinguishing class names across modules/classloaders

Two classes with the same internal name but different `ClassLoader`s are **two distinct `Class` objects**. Filtering solely by `className` can mistakenly apply instrumentation to application plugins, test class loaders, framework-generated classes, or other tenants. In production, whitelist **module/loader/code source location** as needed and avoid instrumenting agent/helper classes.

A class in the `java.base` module differs from an application class in the unnamed module; using `Instrumentation.redefineModule` or opening a package does not place them in the same classloader or trust domain.

### Dangerous mistakes inside callbacks

- Returning corrupted bytecode will cause `ClassFormatError`, `VerifyError`, or `LinkageError`.
- Reading `classfileBuffer` as UTF-8 text in a callback is wrong: it is a **binary class file**, not Java source code.
- Instrumenting bootstrap classes or classes serving the logger/exporter can cause infinite recursion.
- Do not send a synchronous HTTP request on every load event; latency can spike drastically or deadlock.
- Do not swallow all exceptions and claim instrumentation succeeded. The Javadoc specifies fail-open rules for exceptions in the transformer chain; check tests/metrics rather than assuming "no exception" means the method was transformed.
- If bytecode rewriting is needed, use a proven API/library instead of modifying offsets or the constant pool via arbitrary byte replacement.

## 7. Retransformation and redefinition: two ways to modify loaded classes

| Criterion | `retransformClasses` | `redefineClasses` |
| --- | --- | --- |
| Input data | `Class<?>` and the registered transformer chain | `ClassDefinition(clazz, byte[])` supplying replacement bytes |
| Required manifest capability | `Can-Retransform-Classes` | `Can-Redefine-Classes` |
| Runtime check | `isRetransformClassesSupported()` | `isRedefineClassesSupported()` |
| Per-class check | `isModifiableClass(clazz)` | Same |
| Invokes transformers? | Yes, per capable/incapable rules | Transformers can participate in redefine |
| Practical use case | Adding/changing instrumentation on loaded classes | Replacing a class's bytes per supported contract |
| Unlimited new methods/fields? | No, structural restrictions apply | No, structural restrictions apply |
| Active stack frames | Currently executing frames may continue using old bytecodes | Currently executing frames may continue using old bytecodes |
| Resets static fields/instances? | Does not reset automatically | Does not reset automatically |
| Prevents all deploy races? | No | No |

**Retransform is not "re-reading the `.class` file from disk".** The Javadoc states that the JVM starts from a representation of the initial class-file bytes, reuses previous results from incapable transformers, and re-runs capable transformers. The constant pool/layout of the input bytes **is not necessarily byte-for-byte identical** to the original source on disk.

A method with an active stack frame during redefine/retransform may **continue running the old bytecode** for that frame, while new invocations use the updated version. Therefore, do not use hot swapping to instantaneously fix all in-flight business transactions; for safety, you need an application-level rollout/rollback strategy.

### Capability checks in code

~~~java
Instrumentation inst = ...;      // Passed by the JVM to premain/agentmain.
Class<?> target = ...;           // The actual loaded class.
if (inst.isRetransformClassesSupported()
        && inst.isModifiableClass(target)) {
    inst.retransformClasses(target);
}
~~~

This is a snippet inside a method that has `Instrumentation`. When the capability is absent, **do not** attempt the call and broadly catch and ignore it; report "unsupported" in your tool's telemetry. Even if both checks return `true`, structural restrictions or invalid bytes can still cause the call to fail.

With `redefineClasses`, you must prepare new `ClassDefinition` objects and consider related classes in the same batch; do not construct unsigned/unverified replacement bytecode from remote input. A simple observation agent typically **does not** need the redefine capability.

### Why are manifest capabilities not always enabled?

The ability to mutate classes is a powerful privilege. An agent that only counts class loads can choose not to request `Can-Redefine-Classes`. For tools that explicitly need retransformation, set `Can-Retransform-Classes: true` in the manifest and check the VM. Do not grant both just "in case".

## 8. Java 24+: Standard Class-File API makes writing bytecode transformers safer

Starting in **Java 24**, `java.lang.classfile` became a **standard, non-preview API** (JEP 484). It provides `ClassFile`, `ClassModel`, `ClassTransform`, `CodeTransform`, and typed representations of instructions and the constant pool. Java 17 **does not have this stable API**; to write a transformer running on Java 17, you can use a reviewed **compatible bytecode library** such as ASM or Byte Buddy under dependency governance, or stay in observation mode as in Example 1.

To demonstrate the difference between "observation only" and "actual bytecode modification", Example 2 intentionally **replaces one literal `"ORIGINAL"` with `"INSTRUMENTED"`** in `MetricTarget.value()`. This is **a behavior-changing transformation** for a clear assertion, **not a recommended production monitoring design**. Real-world instrumentation should **add measurements/counters/spans**, preserve business semantics, and avoid altering return data.

### File 1: BytecodeAgent.java — Java 24+

~~~java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassTransform;
import java.lang.classfile.CodeTransform;
import java.lang.classfile.instruction.ConstantInstruction;
import java.lang.instrument.ClassFileTransformer;
import java.lang.instrument.Instrumentation;
import java.security.ProtectionDomain;
import java.util.concurrent.atomic.AtomicInteger;

public final class BytecodeAgent {
    private static final AtomicInteger changedClasses = new AtomicInteger();

    public static void premain(String args, Instrumentation instrumentation) {
        ClassFileTransformer transformer = new ClassFileTransformer() {
            @Override
            public byte[] transform(Module module, ClassLoader loader, String name,
                    Class<?> redefined, ProtectionDomain domain, byte[] bytes) {
                if (!"MetricTarget".equals(name)) {
                    return null;
                }
                ClassFile cf = ClassFile.of();
                CodeTransform changeLiteral = (builder, element) -> {
                    if (element instanceof ConstantInstruction.LoadConstantInstruction value
                            && "ORIGINAL".equals(value.constantValue())) {
                        builder.ldc("INSTRUMENTED");
                    } else {
                        builder.with(element);
                    }
                };
                byte[] rewritten = cf.transformClass(cf.parse(bytes),
                        ClassTransform.transformingMethodBodies(
                                method -> method.methodName().equalsString("value"),
                                changeLiteral));
                changedClasses.incrementAndGet();
                return rewritten;
            }
        };
        instrumentation.addTransformer(transformer);
    }

    public static int changes() {
        return changedClasses.get();
    }
}
~~~

### File 2: BytecodeApp.java

~~~java
public final class BytecodeApp {
    public static void main(String[] args) {
        System.out.println("target result after instrumentation: "
                + new MetricTarget().value());
        System.out.println("transformed class count: " + BytecodeAgent.changes());
    }
}

final class MetricTarget {
    String value() {
        return "ORIGINAL";
    }
}
~~~

### File 3: BYTECODE.MF

~~~text
Manifest-Version: 1.0
Premain-Class: BytecodeAgent

~~~

Here `Can-Retransform-Classes` is unnecessary because the transformation occurs when `MetricTarget` is **first defined** and the transformer is registered in `premain`. Neither redefine nor retransform is invoked, and no extra capability needs to be requested.

### Build and run with JDK 24+

~~~bash
mkdir out24
javac --release 24 -d out24 BytecodeAgent.java BytecodeApp.java
jar --create --file bytecode-agent.jar --manifest BYTECODE.MF -C out24 .
java -javaagent:bytecode-agent.jar -cp bytecode-agent.jar BytecodeApp
~~~

**Exact stdout** run on OpenJDK 24.0.2:

~~~text
target result after instrumentation: INSTRUMENTED
transformed class count: 1
~~~

Do not use `javac --release 17` for this example: standard `java.lang.classfile` only exists from Java 24 onward. If the target application is on Java 17, you can run an agent built for Java 24 on a **JVM 24+ executing Java 17 app classfiles**, but **you cannot** run an agent compiled for Java 24 on a JVM that only has Java 17.

### Explaining the bytecode transform

1. `Instrumentation.addTransformer(...)` registers the callback before `MetricTarget` is defined.
2. The callback filters for internal name `MetricTarget`; unrelated classes return `null`, avoiding instrumenting the entire JVM.
3. `ClassFile.of().parse(bytes)` builds a `ClassModel` from a valid classfile.
4. `ClassTransform.transformingMethodBodies(...)` selects only methods named `value`. The example is intentionally small: in production you should also match the **descriptor** and classloader/module to avoid mistakenly affecting overloads.
5. `CodeTransform` iterates over `CodeElement`s; when it encounters a `ConstantInstruction.LoadConstantInstruction` with value `"ORIGINAL"`, the builder emits an `ldc("INSTRUMENTED")` instruction. All other code elements are preserved via `builder.with(element)`.
6. `cf.transformClass(...)` produces a **valid new `byte[]`**. The agent returns those bytes to the JVM to define the target.
7. `BytecodeApp` calls `new MetricTarget().value()` and receives `INSTRUMENTED`, so this example truly proves the bytecode was altered, **unlike** the `return null` in Example 1.

**Scope of this lesson:** replacing a string constant is only a controlled behavior change to measure the API's effect, not full auto-instrumentation. Timing a real-world method requires handling method entry/exit, returns, exceptions, constructors, stack map frames, class hierarchies, context propagation, and recursion; those bytecode transformations require thorough testing or a reviewed agent instrumentation SDK.

### Why not modify the byte array with string operations?

A class file has a constant pool, bytecode offsets, attributes, metadata, stack maps, and constraints under the JVM Specification. Directly replacing text bytes can corrupt indices, version metadata, or verification. The Class-File API from Java 24 provides typed models/builders for structured manipulation; **however, the API does not automatically prove business semantics remain equivalent**. A transformer that compiles cleanly can still cause logic errors at runtime, so integration tests and staged rollouts are essential.

## 9. Agentmain, Attach API, and JEP 451: restrictions on dynamic loading

In legacy systems, a tool could use the **Attach API** to load an agent into an already-running process via `Agent-Class` and `agentmain(...)`. That mechanism is **not** the recommended default for modern production observability.

**JEP 451, integrated in JDK 21**, introduced warnings when an agent is loaded dynamically and prepares a stricter **integrity by default** policy: future JDK releases may disallow dynamic agent loading by default. The Java SE 25 `java.lang.instrument` Javadoc also notes that loading an agent after startup is implementation-dependent, and on HotSpot there is an **`-XX:+EnableDynamicAgentLoading`** option to explicitly opt in or suppress warnings depending on runtime configuration. Because policies vary by JDK build and configuration, **read the docs for the exact runtime you use** rather than claiming every JDK version permits attach automatically.

### Distinguishing the three cases

| Mechanism | Entry point | Appropriate operational practice |
| --- | --- | --- |
| Startup agent `-javaagent:path` | `premain` | Explicitly configured by the application/deployment owner; preferred for monitoring |
| Executable JAR `Launcher-Agent-Class` | `agentmain` before application `main` | When the agent needs to be packaged with the app and the launcher supports it |
| Dynamic attach agent | `agentmain` while JVM is running | Only if VM/policy/permissions allow; requires auditing and owner consent |

Do not confuse **`agentmain`** with **application `main`**. Having an `agentmain` method does not make an application automatically monitored without an actual launcher or attach mechanism. Simply adding `Agent-Class` to a manifest does not make a running JVM automatically load the JAR.

### Example agentmain signature (not standalone runnable)

~~~java
public static void agentmain(String args, Instrumentation inst) {
    // Initialize transformers and telemetry pipeline after startup,
    // only when deployment and the JVM have explicitly permitted dynamic loading.
}
~~~

This is a **snippet inside an agent class**, not a standalone file. An agent that has both `premain` and `agentmain` can call a shared initialization helper, but it must handle idempotency: avoid registering the same transformer or exporter twice.

**Never instruct users to bypass JVM controls to load JARs into processes they do not manage.** Dynamic attach grants the ability to run code with the target process's privileges and modify bytecode. In real environments, only use it on JVMs you own/manage, with change control, approved agent JARs, proper OS/Attach permissions, and event logging.

### Why choose `-javaagent` for this lesson?

- Explicit deployment configuration at process startup.
- Does not rely on the JDK permitting attach to a running JVM.
- Can observe application classes loaded after `premain`.
- Easy to roll back by removing the startup flag and restarting.
- Simple to test in CI: the same app + JDK + JAR/version produces consistent results.
- Allows governance to verify the agent JAR's signature/SBOM/checksum before deployment.

Loading an agent at startup **is not treated as dynamic agent loading by JEP 451** per its warning scope. Still, every agent must be vetted because it runs inside the Java process.

## 10. The module system: Java 9+ and its impact on agents

Since Java 9, `ClassFileTransformer.transform(...)` has the module-aware form shown in both programs. A class in a **named module** has different package/method visibility than a class on the classpath in the **unnamed module**.

Key points to know:

- The `module` parameter identifies the module being transformed.
- The `loader` parameter identifies the defining classloader; it may be `null` for bootstrap.
- Agent classes are normally loaded by the system classloader and reside in the unnamed module per the package specification.
- The JVM provides readability mechanisms so transformed code can access helper classes from an agent/bootstrap unnamed module in specified situations, but that **does not** resolve all inaccessible/non-public APIs.
- `Instrumentation.redefineModule(...)` allows **adding** reads/exports/opens/uses/provides when the module is modifiable. This is a powerful privilege and should be treated as a security boundary change.
- CLI flags `--add-opens module/package=target` or `--add-exports` also alter access boundaries; use them only when the agent is verified and genuinely needs them.

Do not blindly force open `java.base/java.lang=ALL-UNNAMED` to "fix" an `InaccessibleObjectException`. Identify what access the agent actually needs, verify library version compatibility, prefer public APIs, and minimize the scope of opened modules.

### Helper classes on the bootstrap classpath

`Instrumentation.appendToBootstrapClassLoaderSearch(JarFile)` helps add helper code that must be visible to classes defined by the bootstrap loader. However, helpers loaded via bootstrap cannot simply depend on classes present only on the system classpath; classloader isolation and package placement can trigger `NoClassDefFoundError` or `LinkageError`.

Cases that instrument `java.base` classes require dedicated testing, careful classpath/module packaging, and avoiding recursion when helpers call back into instrumented libraries. **In Examples 1 and 2, we do not need to open modules or append a bootstrap JAR** because we only instrument application classes inside the same demo JAR.

## 11. Designing an observability pipeline with an agent

A modern observability tool does not stop at adding a transformer:

~~~text
Application method call
       |
Instrumented bytecode / telemetry hooks
       |
Span / metric / event creation
       |
Trace context propagation
       |
Sampling / filtering / redaction
       |
Bounded queue + aggregation
       |
Batch exporter (OTLP or chosen backend)
       |
Authenticated TLS transport
       |
Collector / metrics and trace backend
       |
Dashboard / alerting / SLO
~~~

**Never export directly inside `ClassFileTransformer.transform`.** The callback occurs on the class-loading path, where your code may not yet be fully initialized. If the callback creates an HTTP client, loads a serializer, initializes logging, and loads more classes, you can trigger recursive class loading, deadlocks, or high startup latency. A transformer should only perform **short, deterministic** bytecode transformation; runtime telemetry hooks in methods feed into a carefully initialized pipeline.

### How should metrics and traces be generated?

- For **traces**, create spans at request, RPC, or database operation boundaries; ensure context propagation across threads/executors and virtual threads following the conventions of your telemetry system.
- For **metrics**, aggregate counters/histograms for counts, errors, and latency; do not create a new metric per user ID, order ID, or raw URL with unbounded cardinality.
- For **logs**, use sanitized correlation IDs; do not dump method arguments containing credentials or PII.
- For **sampling**, choose an appropriate rate, be aware of bias, and avoid emitting excessive events on synchronous hot paths.
- For **errors**, avoid swallowing exceptions or turning an exception into success; preserve stack traces and application behavior.
- For **export**, bound queues/batches/retries/timeouts; never block request threads indefinitely when the metrics backend is down.

The **OpenTelemetry Java agent** is a current example of zero-code auto-instrumentation: loaded with `-javaagent:path/to/opentelemetry-javaagent.jar`, it supports many libraries and provides exporter and context-propagation configuration. You do not need to write an agent like this lab from scratch if production needs are already met by it. Use an agent version compatible with your JDK/frameworks and governance, and configure service name/resource attributes, exporter endpoint, sampling, and TLS secrets per project documentation.

Example syntax from the OpenTelemetry documentation:

~~~bash
java -javaagent:path/to/opentelemetry-javaagent.jar \
  -Dotel.service.name=orders-api \
  -jar application.jar
~~~

This is a Unix shell example assuming you have a **checksum/version-verified** JAR. Do not download files from unverified URLs, and do not embed secrets on the command line. On Windows PowerShell, write it on one line or use PowerShell line-continuation syntax. Never claim an agent will export data successfully if the exporter/collector has not been configured.

## 12. How do JFR, MXBeans, and bytecode agents complement each other?

**JFR** captures runtime events such as allocations, GC, thread scheduling, lock contention, and profiling samples; it is usually the best choice for performance analysis. You can create custom JFR events using `jdk.jfr.Event` if needed, without modifying bytecode for individual methods.

**JMX/MXBeans** expose JVM/application status and counters, such as `ThreadMXBean`, `MemoryMXBean`, and `GarbageCollectorMXBean`, which can be monitored over time. MXBeans do not automatically create distributed traces or cross every HTTP client library.

**A Java agent** modifies/observes class definitions and can attach telemetry hooks into framework APIs that the application does not instrument directly. An agent does not replace JFR or JMX: it is one component in an observability architecture.

| Question | First choice |
| --- | --- |
| Why are GC pauses increasing? | JFR/GC metrics |
| Where is an HTTP request spending time across multiple services? | Distributed tracing/OpenTelemetry |
| How many platform threads and how much CPU time? | `ThreadMXBean`/JFR |
| Which classes is the application loading? | Class loading metrics, JFR, or an agent callback |
| Want to observe a third-party library without modifying source? | Auto-instrumentation agent if supported |
| Want to know which classes can be retransformed? | `Instrumentation` capability/loaded classes |
| Want to accurately measure retained heap of an object graph? | Heap analysis/profiler; do not use `getObjectSize` alone |
| Need continuous alerting/SLIs? | Metrics/exporter + backend, not `ClassFileTransformer` alone |

## 13. Performance: reducing footprint and avoiding self-inflicted incidents

### 13.1. Cost at class loading time

A transformer can be called **very frequently** during JVM startup and whenever frameworks generate classes. Filter extremely fast by module/package/class name before parsing the classfile. Do not parse every file before deciding whether to instrument it.

### 13.2. Cost in runtime methods

Instrumentation that adds telemetry calls into hot methods can:
- increase instruction count, allocations, and CPU time;
- affect JIT inlining and optimizations;
- complicate stack traces and exception paths;
- create additional objects and GC pressure;
- change behavior when thread scheduling shifts.

Benchmark **with and without the agent** under identical load/JDK/config, monitoring p50/p95/p99 latency, CPU, GC, allocations, startup time, and memory footprint. Do not look at a single unit test's output and claim "zero overhead".

### 13.3. Excluding agent/helper/exporter classes

A trace exporter typically uses an HTTP client, DNS, thread pools, and a logger. If the agent also instruments the libraries the exporter uses, it can create a loop:
`instrumented HTTP call → export span → instrument exporter HTTP call → export another span → ...`

Define exclusions for agent classes, exporter libraries, or proper SDK suppression/context mechanisms. Do not resolve this loop by catching an exception at the end of recursion.

### 13.4. Thread safety in callbacks

`ClassFileTransformer` can run across multiple class loaders and threads. All mutable state must be thread-safe. Program 1 uses `AtomicInteger`, while the second transformer modifies no shared data other than a single counter. Do not share a single `ByteArrayOutputStream` or mutable visitor across callbacks without resetting or isolating it.

### 13.5. Intentional fail-open / fail-closed configuration

An observability agent should generally **fail open with respect to business flows** (do not let an exporter outage crash the application), while **failing closed on integrity/security policy** when bytecode is invalid, agent data is untrusted, or configuration forbids it. No single error-handling strategy fits every deployment:
- Telemetry export errors: bound and drop after a deadline + record metrics.
- Requested class transformation errors: report the failure; do not silently claim instrumentation succeeded.
- Agent errors in `premain`: can cause JVM startup to abort; test on a canary first.
- Mistakenly instrumenting a critical class: rolling back by **removing the flag and restarting** is usually more reliable than trying to hot-uninstrument every class.

## 14. Agent security: privileged code inside the JVM

An agent can inspect class metadata, class bytes, and sometimes sensitive runtime data. Running an agent is equivalent to approving **a library with very broad privileges in the process**:

| Risk | Mitigation |
| --- | --- |
| Tampered JAR or supply-chain compromise | Pin versions, checksums/signatures, SBOM, allowlisted artifacts |
| Agent reads arguments/headers carrying secrets | Redaction, sensitive-field denylist, never log raw payloads |
| Telemetry exported outside trusted boundaries | Collector allowlist, TLS, auth, egress policy |
| Accidentally instrumenting internal/JDK classes | Include/exclude scopes, integration tests, classloader filters |
| Uncontrolled remote/dynamic attach | JEP 451 policy, explicit opt-in, and owner approval |
| Unnecessary module opening | Least privilege, audit `--add-opens`/`redefineModule` |
| Agent overhead/DoS | Bounded queues, sampling, circuit breakers, perf budgets |
| Agent fails in `premain` | Canary startup checks, rollback flag/version |
| Object retention via static caches | Weak keys/loader lifecycle, remove listeners and close exporters |
| Long-lived classes retransformed repeatedly | Idempotent transformation, versioned state, compatibility tests |
| Accidentally exposing heap/class names | Access controls on JFR/JMX/profiler/trace backends, retention policy |

**Never use an agent to bypass security controls or modify a JVM without authorization.** Treat an agent JAR as a security-reviewed artifact just like application code, and evaluate the licenses and dependencies of instrumentation libraries as well.

### Why isn't `getObjectSize` used to gauge user heap usage?

`Instrumentation.getObjectSize(obj)` returns an estimate of the **shallow storage** size of the object, with JVM-dependent alignment and layout. If the object holds references to a `Map`, `List`, byte array, direct buffer, or native memory, the result does not reflect total retained heap. To analyze memory leaks, use heap dumps, JFR allocation profiling, or a dedicated profiler with security policies and bounded overhead.

## 15. ClassLoaders, modules, and agent lifecycle in large applications

Server/plugin applications can create multiple classloaders for the same class name. An agent should not:
- hold unbounded strong references to every `ClassLoader` in a static map;
- use `Class<?>` as a permanent cache key when the application supports hot redeployment;
- assume a class name uniquely identifies a single definition;
- automatically place helpers on the bootstrap classpath unless genuinely needed;
- forget to clean up executors, schedulers, and exporters on shutdown.

For per-classloader caches, consider weak references or lifecycle hooks to prevent memory leaks. Do not cache a `byte[]` class file indefinitely for every class. When multiple retransformations occur, you must understand the transformer chain and current class version; a non-idempotent change can insert the same hook twice.

### Repeated retransform is not a repeated business operation

In Example 1, target callbacks are load=1, retransform=1, yet `ObservedTarget.work()` is invoked twice without **changing its result**. The `transform` callback happens during class definition/redefinition/retransformation, **not** on each method invocation. To measure every invocation, you must **actually add bytecode hooks** or instrument through existing library APIs. Confusing these leads to incorrect metrics when class-load counts are treated as request counts.

### Metadata vs. application execution

Do not use `ClassFileTransformer` to measure a method's execution duration by timing the callback itself. Callback duration only reflects **instrumentation** activity, not application method execution. For production method latency, use runtime tracing/timing hooks.

## 16. Troubleshooting: where does each error come from?

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `Failed to find Premain-Class manifest attribute` | JAR missing the manifest entry | Check `jar --describe-module`/`jar tf` and manifest |
| JVM does not invoke `premain` | Missing `-javaagent`, wrong path or class name | Verify command line and class name in manifest |
| `ClassNotFoundException` loading agent | Agent JAR missing class/helper/dependency | Package properly for system loader/JPMS |
| `NoClassDefFoundError` from helper | Agent helper in wrong loader/module | Check dependency placement/bootstrap |
| Agent runs but misses target class | Target loaded before `addTransformer`, wrong filter | Verify internal form of `className`; retransform if supported |
| `className` has slashes but filter uses dots | No match | Use `com/example/Service` |
| `classBeingRedefined==null` | Initial class load | Normal condition, not an error |
| Transformer returns `null` and behavior is unchanged | `null` means no transform | Return well-formed new bytes if you intend to modify |
| `isRetransformClassesSupported()==false` | Manifest did not request it, or JVM denied it | Check `Can-Retransform-Classes` and runtime |
| `UnmodifiableClassException` | Specific class is not modifiable | Check `isModifiableClass`, do not force |
| `UnsupportedOperationException` on retransformation | Capability/transform type unsupported | Do not retry infinitely; report limitation |
| `VerifyError` or `ClassFormatError` | Invalid bytecode/stack maps | Use Class-File API/standard library and test |
| `LinkageError` after transformation | Classloader/module/definition mismatch | Separate loaders/modules and avoid structural changes |
| Startup hangs | Transformer performs I/O or recursion | Filter first; remove synchronous exporters |
| No retransform callback even though load callback ran | `addTransformer` lacked `canRetransform=true` | Register with proper flag; ensure manifest/runtime allow |
| Target result stays `ORIGINAL` in Example 2 | Target loaded before transformer or wrong method filter | Check JAR/class loading order and names |
| `NoClassDefFoundError: java/lang/classfile/...` | Running Java 24 example on an older JDK | Use JDK 24+ or a compatible bytecode library |
| JAR missing `Agent-Class` on attach | Dynamic manifest entry missing | Only load if runtime permissions and policy allow |
| Dynamic agent loading warning | JEP 451/HotSpot policy | Prefer startup `-javaagent`; check runtime docs |
| `InaccessibleObjectException` | Module has not opened package needed for reflection | Check public APIs and grant minimal scope; never open indiscriminately |
| `getObjectSize` returns different number in CI | Different layout/architecture/JDK | Assert positivity or treat as approximate |
| Behavior remains instrumented after `removeTransformer` | Class bytes were transformed earlier | Roll back with tested class retransform/redefine or restart |
| Missing traces/metrics | Transformer present without hooks/exporter | Design pipeline and implement runtime hooks |
| Logs leak request tokens | Telemetry payload not redacted | Data minimization + redaction policy |
| JFR has events but OTel traces are missing | Two signal systems with different contracts | Configure JFR/profiler and tracing separately |
| App slows down after deploy | Instrumenting too many hot paths | Sampling/exclusions/performance profiling, rollback |
| Agent JAR from unknown source | Supply-chain risk | Do not run; verify provenance |

### Testing by running without the agent

~~~bash
java -cp observe-agent.jar ObservedApp
~~~

This is **not** a valid test for this lesson because `ObservedApp` directly calls `ObserveAgent.started()/requestRetransform` and assumes `premain` supplied `Instrumentation`. In a production application, business-logic libraries should not **require** an agent to always be present as in this demo. The lesson intentionally has the app call helpers to display status; in production, keep the application running normally when the agent is absent by using clear no-op/fallback telemetry APIs.

## 17. Test checklist for modern agents

| Scenario | Expected outcome |
| --- | --- |
| `-javaagent` JAR manifest has `Premain-Class` | JVM invokes `premain` before `main` |
| Missing `Premain-Class` at startup | JVM aborts / reports manifest error |
| Passing `=demo` option | `premain` receives string `"demo"` |
| Agent has no missing classloader dependencies | Startup succeeds |
| Target class loaded after transformer | Callback sees exact `className` |
| Class name has a package | Uses slash-separated internal form |
| Different `ClassLoader`s with same binary name | Filter does not confuse identities |
| Class loaded before transformer | Does not receive a retroactive load callback |
| Transformer returns `null` | Application behavior unchanged |
| Transformer returns valid `byte[]` | Application uses modified class bytes |
| Java 24+ ClassFile API | Compiles/runs on JDK 24+, not JDK 17 |
| Transformer matches method descriptor | Does not mistakenly transform overloads |
| Transformer changes `ORIGINAL` → `INSTRUMENTED` | Output actually changes; one class modified |
| `Can-Retransform-Classes` + runtime supported | `isRetransformClassesSupported` is `true` |
| Retransform a modifiable class | Capable transformer callback receives `classBeingRedefined` |
| Retransform an unmodifiable class | Fails / does not attempt to modify |
| Basic observation-only after retransform | Target method still returns `DONE` |
| `removeTransformer` | Unregisters; in-flight callbacks may still occur |
| Snapshot `getAllLoadedClasses` | Contains target `Class`, but is not a history |
| `getObjectSize(target) > 0` | Shallow estimate; do not assert exact byte count |
| Agent JAR with dependencies | Classloader/module resolution is correct |
| Named module target | Agent module/readability/opens are correct |
| Multiple agents | Transformer order and composition results verified |
| Invalid transformed bytes | Detected by JVM verification/linkage |
| Callback recursively triggers itself | Guard/exclusion prevents deadlock |
| Agent startup with export backend down | App still satisfies fail-open policy by design |
| Bytecode transformer on newer JDK class version | Supported or warns clearly; does not silently corrupt |
| Java 21+ dynamic attach | Warning/opt-in policy per runtime |
| Unauthorized dynamic attach | Disallowed; event audited |
| Trace context across threads | Parent/span propagation works properly |
| Sensitive method args | Redacted; secrets not transmitted |
| Metric dimensions | Bounded cardinality |
| Agent memory/CPU overhead | Within SLO budget |
| Agent removal/rollback | Clear whether restart or untransform is needed |
| ClassLoader unload/redeploy | Caches do not hold references indefinitely |
| Container custom JRE missing `java.instrument` | Reports runtime module issue |
| OpenTelemetry agent version upgrade | Regression-tested across JDK/framework/telemetry exporter |
| JFR complement | Events verified separately from agent traces |

## 18. Common misconceptions

| Misconception | Accurate explanation |
| --- | --- |
| "An agent is a library placed on the classpath." | Needs an entry point + manifest and `-javaagent`/attach mechanism |
| "`premain` runs after application `main`." | Startup `premain` runs before `main` |
| "`premain` sees every JVM class at class-load time." | Some classes are already loaded before `premain` |
| "An agent can `new Instrumentation()`." | Interface supplied by the JVM via entry point |
| "`ClassFileTransformer` callback runs on every method call." | It runs on class definition/redefine/retransform |
| "Returning `null` tells the JVM to drop the class." | `null` means leave the classfile unchanged |
| "Modifying `byte[] classfileBuffer` directly is right." | Do not mutate input; create a new `byte[]` |
| "`getAllLoadedClasses` is an event stream." | It is a point-in-time snapshot when called |
| "`getObjectSize` is retained heap size." | Shallow estimate only, implementation-dependent |
| "`isModifiableClass` `true` means any change is valid." | Structural/bytecode restrictions still apply |
| "`retransform` can freely add any new fields/methods." | The JVM restricts structural changes |
| "`removeTransformer` restores original bytecode." | Does not automatically undo applied transformations |
| "`Can-Retransform-Classes` is purely decorative metadata." | It participates in granting the actual capability |
| "`Can-Redefine-Classes` is always required for every agent." | Only request when redefine is needed |
| "JEP 451 bans all `-javaagent` usage." | The JEP targets dynamic loading; startup `-javaagent` is explicit |
| "Dynamic agent loading is always enabled." | Depends on JDK/version/flags/permissions |
| "SNI/modules/loaders are unrelated to instrumentation." | Modules and classloaders determine identity and access |
| "An agent in the unnamed module opens every private package." | No; JPMS access constraints still apply |
| "Java 17 has the stable `java.lang.classfile` API." | Standard API since Java 24 (JEP 484) |
| "Seeing transformed class output means production-safe." | Example changes behavior; correctness/perf testing is required |
| "OTel agent and JFR are the same system." | One auto-instruments traces; the other records JVM events |
| "A Java agent exports tracing automatically via `Instrumentation`." | Requires hooks/SDK/exporter/context |
| "Having an agent JAR grants permission to load it into any JVM." | Management privileges and integrity/security policies are mandatory |
| "Blocking I/O in a transformer doesn't affect the app." | Class loading/startup can slow down or deadlock |
| "An agent static cache of `ClassLoader` is harmless." | Can prevent class unloading and cause memory leaks |
| "Method latency equals transform callback duration." | Callback measures class definition, not method invocation |
| "No exception means the bytecode is definitely right." | Must verify outputs, bytecode validation, and integration behavior |

## 19. Self-check questions

1. What is a Java agent? — Code loaded by the JVM via the agent mechanism to observe/transform classes.
2. What is the standard API? — `java.lang.instrument` in `java.instrument`.
3. Who supplies the `Instrumentation` instance? — The JVM, via `premain`/`agentmain`.
4. What is the explicit startup approach for production? — `-javaagent:path/to/agent.jar` with a trusted JAR.
5. What does a startup manifest require? — `Premain-Class`.
6. What does an agent loaded after startup require? — `Agent-Class` and `agentmain`, when runtime policy permits.
7. When does `premain` run? — Before application `main`.
8. Are all classes guaranteed to load after `premain`? — No.
9. What does `addTransformer` take? — A `ClassFileTransformer` callback.
10. Can callbacks run on multiple threads? — Yes.
11. Does `className` use dots or slashes? — Internal name with slashes.
12. When is `classBeingRedefined` `null`? — On a new class definition.
13. What does returning `null` mean? — Do not modify bytes.
14. Should `classfileBuffer` be mutated? — No.
15. What does `isRetransformClassesSupported` depend on? — Manifest capability and the JVM.
16. Does `isModifiableClass` guarantee every transform will succeed? — No.
17. What does `retransformClasses` do? — Requests re-running transformation for already-loaded classes.
18. How does `redefineClasses` differ? — Supplies a `ClassDefinition` with new bytes.
19. Why do structural restrictions exist? — The JVM must maintain compatible class/runtime state.
20. Can an active frame continue executing old bytecode? — Yes.
21. Does `removeTransformer` automatically roll back bytes? — No.
22. What does `getObjectSize` measure? — Shallow approximation, not retained heap.
23. What does `getAllLoadedClasses` return? — Snapshot `Class[]` currently loaded.
24. How does `addTransformer(..., false)` differ from `true`? — `false` does not participate in re-running capable transformers on retransform.
25. Does the Java 17 demo agent change behavior? — No, the callback returns `null`.
26. Why is a retransform callback still observed? — Both manifest and runtime grant capability and the target is modifiable.
27. Which new API does the Java 24 example need? — `java.lang.classfile`.
28. Since which JDK is the Class-File API stable? — 24.
29. Which literal does the Java 24 demo transform? — `ORIGINAL` to `INSTRUMENTED`.
30. Is that a good production auto-observability approach? — No, it only proves real transformation.
31. What is JEP 451 about? — Warnings on dynamic agent loading and moving toward integrity-by-default.
32. Does JEP 451 prohibit startup `-javaagent`? — Not within its described scope.
33. Can an agent bypass modules arbitrarily? — No; only open intentionally with authorization and review.
34. Why must exporters be excluded? — To avoid telemetry recursion.
35. Should you export over HTTP inside a `transform` callback? — No.
36. Does an agent counting class loads count requests? — No.
37. When choose JFR over an agent? — To profile JVM events without modifying method bytecode.
38. When choose MXBeans? — To read JVM/application state and counters.
39. When choose the OpenTelemetry Java agent? — To auto-instrument libraries/traces per docs.
40. How do you verify agent performance? — Compare latency, CPU, GC, startup, and allocations with/without the agent.
41. How must a production agent JAR be protected? — Pin versions/checksums, least privilege, supply-chain review.
42. What if the telemetry backend is unavailable? — Bounded buffers/retries/fail-open per SLO and policy.
43. What if an agent fails in `premain`? — The JVM may fail to start; roll out on canary first.
44. What if classloaders redeploy continuously? — Avoid strong caches retaining `ClassLoader`/`Class` forever.
45. How do you disable an agent quickly? — Usually remove the startup flag and restart per deployment, checking side effects.
46. When private module access is needed? — Evaluate privileges and open the minimal scope.
47. Should stack traces containing PII be copied into logs? — Not without redaction.
48. Can dynamic attach be used on a JVM you do not manage? — No.
49. Why compare loaded-class callbacks with a target list? — To distinguish load events from a loaded snapshot.
50. If an agent is built for Java 24, can it run on JVM 17? — No; bytecode/API requires JVM 24+.

## 20. Current official sources

- [Java SE 25 — java.lang.instrument package](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/package-summary.html): agent entrypoints, JAR manifest, startup/dynamic loading, module/classloader behavior.
- [Java SE 25 — Instrumentation](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/Instrumentation.html): transformer registration, retransform/redefine capabilities, `getObjectSize`, loaded classes, and `redefineModule`.
- [Java SE 25 — ClassFileTransformer](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/ClassFileTransformer.html): 6-parameter callback, transformer chain, returning `null`/new bytes, and retransform semantics.
- [Java SE 25 — ClassDefinition](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/ClassDefinition.html): replacing bytes via `redefineClasses`.
- [Java SE 25 — UnmodifiableClassException](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/UnmodifiableClassException.html): error when a class cannot be modified.
- [Java SE 25 — ClassFile](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/classfile/ClassFile.html): Class-File API parse/transform/build bytes.
- [Java SE 25 — ClassTransform](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/classfile/ClassTransform.html): `transformingMethodBodies`.
- [Java SE 25 — CodeTransform](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/classfile/CodeTransform.html): transformation of code elements.
- [Java SE 25 — LoadConstantInstruction](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/classfile/instruction/ConstantInstruction.LoadConstantInstruction.html): model of `ldc` constant instructions.
- [OpenJDK — JEP 484 Class-File API](https://openjdk.org/jeps/484): Class-File API finalized in JDK 24.
- [OpenJDK — JEP 451 Dynamic Agent Loading](https://openjdk.org/jeps/451): preparing integrity-by-default and dynamic attach warnings.
- [Oracle Java SE 25 — Java Flight Recorder API](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/package-summary.html): JVM runtime events and custom JFR events.
- [OpenTelemetry — Java Instrumentation Ecosystem](https://opentelemetry.io/docs/languages/java/instrumentation/): manual vs. automatic instrumentation and context propagation.
- [OpenTelemetry — Zero-code Java Agent](https://opentelemetry.io/docs/zero-code/java/agent/): current Java agent for many libraries/frameworks.
- [OpenTelemetry — Java Agent Getting Started](https://opentelemetry.io/docs/zero-code/java/agent/getting-started/): `-javaagent` and service/exporter configuration, supported libraries.

**Conclusion:** Modern Java agents use `-javaagent` + `Premain-Class` so the JVM calls `premain(String, Instrumentation)` **before application `main`**. `Instrumentation` can register `ClassFileTransformer`s, observe class loading, and request `retransformClasses`/`redefineClasses` when permitted, but must check capabilities and structural restrictions. **Returning `null`** from a transformer means observation only, whereas **returning a well-formed new `byte[]`** actually replaces the class. Starting with Java 24, the standard **Class-File API** is the typed option when writing custom bytecode transforms. For production, prefer proven observability agents/SDKs, intentional startup configuration, redaction, bounded telemetry pipelines, overhead measurement, and JAR security; do not rely on uncontrolled dynamic attach or treat observability tools as a way to bypass JVM policy.
