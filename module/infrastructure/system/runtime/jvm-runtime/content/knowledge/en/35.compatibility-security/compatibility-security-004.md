# Agents, Instrumentation, and Bytecode Transformation During Class Loading

A Java agent is a component loaded into a JVM to observe or modify application behavior. Through the Java Instrumentation API, an agent can register class file transformers, monitor loaded classes, request JVM retransformation or redefinition within supported limits, and access certain runtime information. This is the foundation of many APM tools, profilers, code coverage tools, tracing libraries, mocking frameworks, and runtime diagnostics.

Instrumentation directly affects the class loading path and executing code. A transformer can alter method bodies, inject timing probes, propagate tracing context, or modify bytecode before the JVM defines a class. Consequently, an agent is both a powerful operational tool and part of the trusted computing base: a faulty agent can cause classes to fail verification, alter semantics, increase latency, cause classloader leaks, or expose sensitive data.

This lesson explains startup agents and dynamic attach, the Instrumentation API, the `ClassFileTransformer` contract, differences between load-time transformation, retransformation, and redefinition, JVM schema limits, interactions with classloaders and the module system, JDK compatibility, security risks, and a safe deployment workflow.

## 1. Where Do Java Agents and Instrumentation Fit in the JVM?

A Java class is compiled into a class file containing a constant pool, field/method metadata, bytecode, and attributes. When a classloader defines a class, the JVM validates the format, links references, and verifies bytecode before the class is used.

An agent can participate in this process by receiving the class file byte array and returning a transformed byte array:

~~~mermaid
flowchart TD
    A["Classloader receives class bytes"] --> B["ClassFileTransformer chain"]
    B --> C["Transformed bytecode"]
    C --> D["JVM defines / links class"]
    D --> E["Verification and preparation"]
    E --> F["Class is used and executed"]
    G["Java agent"] --> H["Instrumentation API"]
    H --> B
~~~

The diagram shows the high-level flow. Exact details of transformation order, byte caching, and whether transformers are re-invoked depend on the operation type (load, retransform, redefine) and whether a transformer was registered as retransformation-capable.

### 1.1. What Can an Agent Do?

An agent typically performs one or more of the following tasks:

- Inject probes at method entry/exit to measure duration or count invocations.
- Capture call stacks, exceptions, or context for distributed tracing.
- Modify bytecode to support coverage, profiling, or testing.
- Track class loading, class unloading, and classloaders.
- Add observability to frameworks or libraries lacking built-in instrumentation.
- Retransform certain already-loaded classes when supported by the runtime.

An agent is not a sandbox. Agent code runs inside the same JVM and usually has the privileges of the application process. If an agent is permitted to read sensitive data or transform bytecode, it can affect nearly any logic in the process.

### 1.2. Java Agent vs. Native Agent

| Type | Mechanism | Common Purpose |
|---|---|---|
| Java agent | `-javaagent`, `Instrumentation`, `ClassFileTransformer` | Transform class files, observe classes and methods |
| Native JVMTI agent | `-agentlib` or `-agentpath` | Debugging, native profiling, VM-level events and capabilities |
| JNI library | `System.loadLibrary`, `System.load` | Call native functions from Java |

These three mechanisms can be used together, but they are not synonymous. A Java agent uses the Instrumentation API; JVMTI is a native interface for tools interacting deeply with the VM; JNI is the mechanism for invoking native code from Java.

## 2. Startup Java Agents with `-javaagent`

A startup agent is loaded when the JVM starts, before invoking the application's `main()`. This is generally the most predictable and controllable deployment mode because the agent is explicitly declared on the command line.

~~~bash
java -javaagent:observability-agent.jar -jar service.jar
~~~

Agent-specific options can be passed:

~~~bash
java -javaagent:observability-agent.jar=service=checkout,mode=profile -jar service.jar
~~~

Everything after the `=` sign is passed as the options string to the `premain` method. The agent defines how this string is parsed.

### 2.1. Agent JAR Manifest

An agent JAR must declare the appropriate entries in its manifest:

~~~text
Manifest-Version: 1.0
Premain-Class: com.example.agent.ObservabilityAgent
Can-Redefine-Classes: true
Can-Retransform-Classes: true
Can-Set-Native-Method-Prefix: false
~~~

Key attributes:

| Manifest attribute | Meaning |
|---|---|
| `Premain-Class` | Name of the class containing the startup entry point |
| `Agent-Class` | Name of the class containing the dynamic attach entry point |
| `Can-Redefine-Classes` | Agent requests permission to redefine classes if supported by the JVM |
| `Can-Retransform-Classes` | Agent requests permission to retransform classes if supported by the JVM |
| `Can-Set-Native-Method-Prefix` | Agent requests permission to set a prefix for native method resolution |

Capabilities are not automatically granted merely because the agent requests them. Check `Instrumentation.isRedefineClassesSupported()`, `isRetransformClassesSupported()`, and per-class modifiability before invoking the API.

### 2.2. The `premain` Entry Point

The agent class provides one of two signatures:

~~~java
public static void premain(String agentArgs, Instrumentation inst)
~~~

or:

~~~java
public static void premain(String agentArgs)
~~~

If both exist, the JVM prefers the signature accepting `Instrumentation`. Example:

~~~java
package com.example.agent;

import java.lang.instrument.Instrumentation;

public final class ObservabilityAgent {
    private ObservabilityAgent() {}

    public static void premain(
            String agentArgs,
            Instrumentation instrumentation) {
        AgentConfig config = AgentConfig.parse(agentArgs);
        ClassFileTransformer transformer =
            new TimingTransformer(config);
        instrumentation.addTransformer(transformer, true);
    }
}
~~~

The example uses `AgentConfig` and `TimingTransformer` to illustrate the rest of the lesson. Real-world agents should validate options, handle initialization errors, and avoid slowing down startup.

### 2.3. Ordering Multiple Startup Agents

If the command line specifies multiple `-javaagent` flags, the JVM invokes `premain` in declaration order. Transformers registered during those calls participate in the transformation pipeline per Instrumentation API rules.

Example:

~~~bash
java \
  -javaagent:tracing-agent.jar \
  -javaagent:coverage-agent.jar \
  -javaagent:security-agent.jar \
  -jar service.jar
~~~

Do not assume two agents are completely independent. The first agent can alter the bytecode received by the second agent; two agents can instrument the same method, change stack traces, or alter advice execution order. Test the exact agent combination used in the production command line.

### 2.4. Errors in `premain`

The JVM invokes `premain` before application `main()`. If a startup agent fails to initialize per Java launcher rules, the JVM can abort startup and never invoke application `main()`. Therefore:

- Validate the agent JAR and manifest prior to deployment.
- Keep startup logic brief with clear error logging.
- Avoid synchronous connections to external services unless strictly necessary.
- Maintain a controlled deployment configuration mechanism to disable the agent.

## 3. Dynamic Attach with `agentmain`

In addition to startup agents, a JVM can load a Java agent into a running process via the Attach API when permitted by the runtime and environment. This is how certain profilers and diagnostic tools connect to a service without a restart.

A dynamic agent JAR declares:

~~~text
Manifest-Version: 1.0
Agent-Class: com.example.agent.ObservabilityAgent
Can-Retransform-Classes: true
Can-Redefine-Classes: true
~~~

Common entry points:

~~~java
public static void agentmain(
        String agentArgs,
        Instrumentation instrumentation)
~~~

or:

~~~java
public static void agentmain(String agentArgs)
~~~

Example from the attaching tool's side:

~~~java
import com.sun.tools.attach.VirtualMachine;

public final class AttachAgent {
    public static void main(String[] args) throws Exception {
        String pid = args[0];
        String agentJar = args[1];

        VirtualMachine vm = VirtualMachine.attach(pid);
        try {
            vm.loadAgent(agentJar, "mode=diagnostic");
        } finally {
            vm.detach();
        }
    }
}
~~~

The Attach API belongs to the `jdk.attach` module in the JDK. Attaching tools may need to run as an appropriate OS user within the same process namespace. Some minimal runtime images omit this module and its tools.

### 3.1. Dynamic Attach vs. Startup Agent

| Aspect | Startup `-javaagent` | Dynamic attach |
|---|---|---|
| Timing | At JVM startup, before app `main` | After the JVM is already running |
| Entry point | `premain` | `agentmain` |
| Manifest declaration | `Premain-Class` | `Agent-Class` |
| Already-loaded classes | Agent can register transformers before most application loading | Modifying loaded classes requires retransform/redefine and matching capabilities |
| Operations | Explicit in startup configuration | Depends on attach mechanism, permissions, and runtime policy |
| Reproducibility | Easy to reproduce via deployment config | Must record who attached, when, and which agent |

Dynamic attach is convenient for incident troubleshooting but expands the governance surface. Establish approval, auditing, and allowlisting for permitted agents.

### 3.2. JEP 451 and Dynamic Agent Loading Warnings

JEP 451 introduced warnings for dynamically loading agents via the Attach API in JDK 21, preparing to disallow it by default in future JDK releases. Depending on the runtime version, operators may see warnings when an agent is dynamically loaded; `-XX:+EnableDynamicAgentLoading` is the opt-in flag used on supporting builds to explicitly permit this behavior.

Exact behavior depends on the JDK, vendor, and version. Check release notes and warnings for your target runtime. Startup agents declared with `-javaagent` are a separate mechanism and are not conflated with dynamic attach.

## 4. The Instrumentation API

`java.lang.instrument.Instrumentation` is the primary interface an agent receives from the JVM. It enables registering transformers, querying loaded classes, checking capabilities, and requesting class operations.

Common APIs:

| API | Purpose |
|---|---|
| `addTransformer(transformer)` | Register a non-retransformation-capable transformer |
| `addTransformer(transformer, true)` | Register a retransformation-capable transformer if supported by the JVM |
| `removeTransformer(transformer)` | Unregister a registered transformer |
| `getAllLoadedClasses()` | Retrieve classes currently loaded by the JVM |
| `getInitiatedClasses(loader)` | Retrieve classes initiated by a given loader |
| `isModifiableClass(clazz)` | Check whether a class can be redefined/retransformed |
| `isRedefineClassesSupported()` | Check whether redefinition is supported |
| `isRetransformClassesSupported()` | Check whether retransformation is supported |
| `redefineClasses(definitions)` | Redefine classes using supplied byte arrays |
| `retransformClasses(classes)` | Request re-running the transformation pipeline |
| `getObjectSize(object)` | Estimate the shallow size of an object |
| `appendToBootstrapClassLoaderSearch(jar)` | Add a JAR to the bootstrap classloader search path |
| `appendToSystemClassLoaderSearch(jar)` | Add a JAR to the system classloader search path |
| `redefineModule(...)` | Add certain reads/exports/opens/uses/provides edges to a module |

`getObjectSize()` returns an estimated shallow size, not retained size, and does not traverse the object graph held by the object.

### 4.1. Capability and Modifiability Are Two Separate Checks

A JVM may support retransformation in general while a specific class remains unmodifiable. Check both:

~~~java
if (!inst.isRetransformClassesSupported()) {
    throw new UnsupportedOperationException("Retransformation unavailable");
}

if (!inst.isModifiableClass(targetClass)) {
    throw new IllegalArgumentException("Target class is not modifiable");
}

inst.retransformClasses(targetClass);
~~~

Primitive classes, array classes, certain special VM classes, or implementation-restricted classes may not be modifiable. Do not assume every class returned by `getAllLoadedClasses()` can be modified.

### 4.2. Removing a Transformer

Retain a reference to the transformer so it can be removed:

~~~java
ClassFileTransformer transformer = new TimingTransformer(config);
inst.addTransformer(transformer, true);

// When the agent stops or instrumentation is no longer needed:
boolean removed = inst.removeTransformer(transformer);
~~~

`removeTransformer` prevents the transformer from participating in subsequent transformations per API rules. It does not automatically revert previously transformed bytecode. Reverting classes requires an explicit retransform/redefine strategy and an understanding of the remaining transformer chain.

## 5. `ClassFileTransformer`

`ClassFileTransformer` is a callback that receives class file bytes and can return a new byte array. A transformer may be invoked when a class is first defined, or when the JVM performs retransformation or redefinition according to capabilities and pipeline rules.

### 5.1. `transform` Signatures

Prior to Java 9, the primary method signature was:

~~~java
byte[] transform(
    ClassLoader loader,
    String className,
    Class<?> classBeingRedefined,
    ProtectionDomain protectionDomain,
    byte[] classfileBuffer)
~~~

Java 9 added a `Module`-aware overload:

~~~java
byte[] transform(
    Module module,
    ClassLoader loader,
    String className,
    Class<?> classBeingRedefined,
    ProtectionDomain protectionDomain,
    byte[] classfileBuffer)
~~~

The module-aware overload has a default implementation that remains compatible with the older overload. When writing an agent supporting multiple JDKs, compile and test against the baseline JDK the agent commits to supporting.

### 5.2. Parameter Meanings

| Parameter | Meaning |
|---|---|
| `module` | Module containing the class on JDK 9+ |
| `loader` | Defining classloader; `null` typically represents the bootstrap loader |
| `className` | Internal class name using `/` instead of dots |
| `classBeingRedefined` | `Class` object during retransform/redefine; `null` on initial load |
| `protectionDomain` | Protection domain associated with the class |
| `classfileBuffer` | Input byte array to be read by the transformer |

Class names typically look like `java/lang/String` or `com/example/OrderService`, not `com.example.OrderService`.

### 5.3. Returning `null` vs. a Byte Array

- Return `null` if the transformer does not modify the class.
- Return a new byte array if a transformation occurred.
- Do not mutate `classfileBuffer` directly; allocate a separate output buffer.

Example transformer that only filters target classes without modifying bytes yet:

~~~java
import java.lang.instrument.ClassFileTransformer;
import java.security.ProtectionDomain;

public final class TimingTransformer implements ClassFileTransformer {
    private final AgentConfig config;

    public TimingTransformer(AgentConfig config) {
        this.config = config;
    }

    @Override
    public byte[] transform(
            ClassLoader loader,
            String className,
            Class<?> classBeingRedefined,
            ProtectionDomain protectionDomain,
            byte[] classfileBuffer) {

        if (className == null || !config.shouldInstrument(className)) {
            return null;
        }

        // Read/transform classfileBuffer using a bytecode library.
        // This example leaves bytecode unchanged and returns null.
        return null;
    }
}
~~~

This example shows where class filtering occurs. A transformer performing actual instrumentation must return a valid byte array produced by a bytecode library.

### 5.4. Transformers Can Be Invoked Concurrently

Class loading occurs across multiple threads. The JVM can invoke a transformer concurrently for different classes; transformers must be thread-safe:

- Avoid unsynchronized mutable shared state.
- Avoid holding classloaders/classes/objects indefinitely in static collections.
- Cache metadata using keys that do not keep classloaders alive unintentionally.
- Do not assume a class is transformed only once.
- Handle reentrancy and recursive class loading.

Transformers should execute quickly, avoid blocking on network I/O, avoid launching business workflows, and avoid logging raw bytecode in production.

### 5.5. Exceptions Inside Transformers

If a transformer throws an exception, the JVM continues invoking subsequent transformers; the failing transformer's transformation is treated as if it returned `null`. The exception is not normally propagated directly as a classloader failure.

However, if a transformer returns invalid bytecode, the class can fail parsing, linking, or verification, resulting in `ClassFormatError`, `VerifyError`, or `LinkageError`. Therefore, log transformation failures with controlled detail including class name, agent version, and failure cause.

## 6. Transformation Chains and Multiple Agents

A single class may pass through multiple transformers. Each transformer can receive bytes already altered by prior transformers. Thus, the final result depends on ordering and each transformer's retransformation capability.

At a high level:

1. The JVM starts from the class file bytes appropriate for the operation.
2. Transformer groups are applied according to Instrumentation API rules.
3. Output from an earlier transformer becomes input to the next transformer.
4. The JVM parses, links, and verifies the final result.

### 6.1. Retransformation-Capable vs. Incapable

When registering a transformer:

~~~java
inst.addTransformer(transformer, false); // incapable
inst.addTransformer(transformer, true);  // capable if supported by JVM
~~~

Retransformation-incapable transformers are not re-invoked during each retransform; the JVM reuses their previously recorded transformation output per API rules. Retransformation-capable transformers are re-invoked during retransformation.

Pipeline ordering separates incapable and capable transformer groups; within each group, registration order matters. Native transformers also have corresponding groups. When multiple agents interact, read the Instrumentation API documentation for the target JDK and test the actual ordering rather than assuming all transformers run in one simple flat list.

### 6.2. Avoiding Double Instrumentation

If a transformer injects probes into a method, a subsequent transformation may inject probes a second time unless it detects already-instrumented bytecode. Consequences include:

- Methods recorded twice.
- Timers or tracing spans nested incorrectly.
- Bytecode growing larger on every retransform.
- Advice injected repeatedly, altering semantics.

Common mitigations:

- Design transformations to be idempotent.
- Use custom markers/attributes if the bytecode tool supports them and markers are preserved.
- Detect instrumentation patterns before re-injecting.
- Test repeated retransform/redefine cycles.
- Remove transformers or restore bytes via an explicit strategy.

## 7. Load-Time Transformation, Retransformation, and Redefinition

These three mechanisms are related but distinct.

| Mechanism | When | Bytecode Source | Goal |
|---|---|---|---|
| Load-time transformation | Class is being defined for the first time | Bytes supplied by the classloader | Transform before the class is defined |
| Retransformation | Class is already loaded; JVM re-runs transformation pipeline | Initial class bytes and cached outputs per transformer rules | Apply new/updated capable transformers |
| Redefinition | Class is already loaded; agent provides a new `ClassDefinition` | Bytes supplied by the agent | Replace class definition within VM limits |

### 7.1. Load-Time Transformation

A startup agent can register transformers in `premain`, before application `main` runs. Classes defined after registration pass through the transformer.

Classes already loaded before the transformer is registered are not automatically modified. To instrument them, the agent must verify retransformation/redefinition support and trigger the appropriate operation.

### 7.2. Retransformation

~~~java
if (inst.isRetransformClassesSupported()
        && inst.isModifiableClass(targetClass)) {
    inst.retransformClasses(targetClass);
}
~~~

Retransformation asks the JVM to re-run the transformation pipeline for a class. Capable transformers are re-invoked; incapable transformers reuse recorded outputs per the API contract.

Retransformation does not mean the JVM re-reads the `.class` file from disk. The JVM uses the initial bytes stored for the class and the runtime transformation pipeline.

### 7.3. Redefinition

`redefineClasses()` accepts one or more `ClassDefinition` instances containing a class object and a new byte array:

~~~java
ClassDefinition definition =
    new ClassDefinition(targetClass, replacementBytes);
inst.redefineClasses(definition);
~~~

Redefinition lets an agent supply replacement bytecode directly while still adhering to VM capabilities and limits. Supplied bytes pass through the transformation mechanism per the Instrumentation API contract.

Not every class is modifiable; not every structural change is allowed. If redefinition fails, the JVM throws an exception describing the unsuitable class, bytecode, or capability.

### 7.4. Executing Classes During Redefinition

If a method has active stack frames at the time its class is redefined or retransformed, running frames can continue executing the old bytecode. Subsequent invocations use the new definition. The operation does not automatically re-run the class initializer and does not reset static field state.

This means an agent change does not necessarily switch all threads to new code at the exact same instant. When diagnosing issues, consider both active frames and invocations started after transformation completed.

## 8. Schema Limits When Modifying Loaded Classes

The standard Instrumentation API imposes restrictions on class redefinition and retransformation. On HotSpot and JVMs following common limits, allowed changes generally focus on method bodies and certain attributes, while structural class changes are restricted.

Typically disallowed:

- Adding or removing fields.
- Adding or removing methods.
- Renaming fields or methods.
- Changing method descriptors/signatures.
- Changing the superclass or interface hierarchy.
- Altering structural characteristics the VM requires to remain stable.

Specific details regarding modifiers, nests, record/sealed metadata, and attributes can depend on the VM version. Do not rely on a vendor-specific extension as if it were a portable contract of the Instrumentation API.

### 8.1. Changing Method Bodies Is Usually More Feasible

An agent can modify bytecode inside a method while preserving:

- Method name.
- Descriptor and parameter/return types.
- Field and method counts.
- Inheritance and interface relationships.

For example, adding timers at the start and end of a method is feasible if the transformer emits valid bytecode and preserves exception and control-flow semantics.

### 8.2. Schema Changes Require Classloaders or Different Designs

When fields or methods must be added, common options include:

- Modifying source code and rebuilding/redeploying.
- Using wrappers/decorators or external side tables keyed by object.
- Creating new classes via a new classloader in architectures supporting plugins/reloads.
- Using instrumentation frameworks with dedicated strategies, provided the VM/runtime supports them and the scope is verified.

Do not attempt to bypass redefinition limits by mutating internal VM structures directly; that is not a stable API and can corrupt the process.

## 9. Bytecode Must Remain Valid After Transformation

A transformer does not merely patch a sequence of opcodes. Class files are strictly structured and must pass the verifier.

A class file can contain:

- Magic number and class file version.
- Constant pool.
- Access flags, this/super class, and interfaces.
- Field and method definitions.
- Code attributes and exception tables.
- `StackMapTable` frames.
- Annotations, generic signatures, nest, record, module, and other attributes.

If a transformer edits byte arrays manually via raw offsets without updating related structures, it easily produces a corrupt class file.

### 9.1. Stack, Locals, and Stack Map Frames

Method bytecode tracks an operand stack and local variable slots. When inserting instructions:

- `max_stack` may need to increase.
- `max_locals` may need to change.
- Branch offsets and exception tables must remain accurate.
- `StackMapTable` must match the new control flow.
- Type states at merge points must remain valid.

Some bytecode libraries can recompute max stack and frames, though not every class can be processed if hierarchy resolution or classloaders are unavailable.

### 9.2. Class Version and Constant Pool

The bytecode library must understand the runtime's class file version. Class files from newer JDKs may contain constant pool entries or attributes that older libraries cannot parse. If a library writes the class back at a lower version or drops critical attributes, the class may fail to load or lose metadata.

Test specifically with:

- Lambdas and `invokedynamic`.
- `ConstantDynamic` (`condy`).
- Nest-based access control.
- Records and sealed classes.
- Module descriptors.
- Type annotations and stack map frames.
- Preview class file features.

### 9.3. Use a Bytecode Library

Avoid writing a custom class file parser/serializer for production agents without compelling reasons. Common choices:

| Library | Role |
|---|---|
| ASM | Low-level API for reading, analyzing, and writing bytecode |
| Byte Buddy | Higher-level API for creating/rebasing/redefining classes and attaching advice |
| Javassist | Higher-abstraction API for bytecode/class manipulation |

Select a library version that supports the target JDK's class file version. Test transformed class files against a real verifier/runtime, not just transformer unit tests.

### 9.4. Conceptual Example of Injecting Timing Advice

Method instrumentation typically needs to:

1. Record a timestamp on method entry.
2. Execute the original body.
3. Record a timestamp on method exit.
4. Capture duration even if the method throws an exception.
5. Preserve original return values and thrown exceptions.

~~~java
long start = System.nanoTime();
try {
    return originalCall();
} finally {
    long elapsed = System.nanoTime() - start;
    Recorder.record(methodId, elapsed);
}
~~~

This pseudocode illustrates the semantics. A bytecode transformer must handle every return opcode, exception handler, `synchronized` method, and return type. Advice code must also avoid calling back into instrumented methods in a way that causes recursion.

## 10. Classloader Identity and Transformation Scope

In Java, a class's identity is not solely its binary name; it is tied to its defining classloader. Two classes with the same name defined by two different classloaders are two distinct types.

~~~mermaid
flowchart TD
    A["Class bytes: com.example.Plugin"] --> B["ApplicationClassLoader"]
    A --> C["PluginClassLoader"]
    B --> D["Class identity A"]
    C --> E["Class identity B"]
    D -. "different defining loaders" .- E
~~~

An agent may encounter the same class name loaded multiple times across multiple loaders. Filtering solely by name can cause the agent to instrument the wrong class or instrument too broadly.

### 10.1. `null` Classloader and Bootstrap Classes

In a transformer, `loader == null` usually denotes the bootstrap classloader. Platform classes can load before or during very early JVM initialization. Instrumenting them is harder because:

- The agent might depend on classes not yet available on the bootstrap classpath.
- Loading helper classes can trigger circularities or classloader visibility issues.
- Modifying JDK classes can break internal assumptions.
- Many platform classes are unmodifiable or carry special restrictions.

Only instrument bootstrap classes when there is a clear requirement and thoroughly test on each JDK.

### 10.2. Helper Classes and Bootstrap Search

If transformed bytecode calls helper classes, the target's defining classloader must be able to see those helpers. An agent can use:

~~~java
inst.appendToBootstrapClassLoaderSearch(agentHelperJar);
~~~

or:

~~~java
inst.appendToSystemClassLoaderSearch(agentHelperJar);
~~~

These modify the class search path of the corresponding loader and are not general-purpose solutions for all class visibility issues. Avoid:

- Placing the wrong helper version into the bootstrap namespace.
- Split packages and class name collisions.
- Putting large libraries on the bootstrap classpath, affecting the whole JVM.
- Exposing agent implementation details to application code.

### 10.3. Preventing Classloader Leaks in Agents

Agents typically outlive plugin or webapp application classloaders. If an agent's static registry retains references to `Class`, `ClassLoader`, `Method`, `ProtectionDomain`, or plugin objects, the classloader cannot be unloaded.

Mitigations:

- Use deliberate weak/soft references for appropriate metadata.
- Unregister listeners/transformers when plugin lifecycles end.
- Evict caches keyed by classloader.
- Do not retain class objects indefinitely in static maps.
- Inspect classloader statistics and heap dumps when leaks are suspected.

## 11. The Module System on JDK 9+

The Java Platform Module System restricts which modules can read other modules and which packages are exported or opened. Agents can hit `IllegalAccessError`, `InaccessibleObjectException`, or reflective access failures when helper code accesses unexposed packages.

### 11.1. `exports` vs. `opens`

- **exports:** allows other modules to access public types in the package per module rules.
- **opens:** allows deep reflection into the package, including non-public members via supported reflection mechanisms.

An agent performing deep reflection may need opened packages. A helper calling public types in another module may need read edges and exports.

### 11.2. `--add-exports` and `--add-opens`

Example startup configuration:

~~~bash
java \
  --add-exports java.base/sun.nio.ch=ALL-UNNAMED \
  --add-opens java.base/java.lang=ALL-UNNAMED \
  -javaagent:agent.jar \
  -jar service.jar
~~~

This illustrates access flags, not a recommendation to open internal JDK packages broadly. Grant only the access required for the specific module/agent and test on the target JDK.

### 11.3. `redefineModule`

The Instrumentation API provides `redefineModule()` to add module relationships when a module is modifiable:

~~~java
inst.redefineModule(
    targetModule,
    extraReads,
    extraExports,
    extraOpens,
    extraUses,
    extraProvides
);
~~~

These modifications are additive per the API; agents do not use it to arbitrarily remove existing module relationships. Ensure the exact module, package, and target module receiving access are correctly identified.

## 12. JDK and Bytecode Library Compatibility

Because an agent runs inside the application process, compatibility is more than "the JAR compiles." You must consider:

- The Java version the agent's bytecode was compiled to.
- The target JVM's JDK vendor and version.
- The class file version of classes being transformed.
- Whether the Instrumentation API and Attach API are available.
- Module system and encapsulation rules.
- The bytecode library version.
- Classloader frameworks, application servers, and plugin models.
- Collector/runtime flags and co-located agents in the same process.

### 12.1. Agent Java Baseline

If an agent must support multiple JDKs, choose the lowest supported bytecode baseline and avoid calling newer-JDK-only APIs without a compatibility mechanism. The module-aware `transform` overload was added in Java 9; agents compiled for Java 8 must account for how they interact with newer APIs.

### 12.2. Class File Versions

An older bytecode library may fail to parse newer class files. When the JDK is upgraded, applications can begin producing classes with newer versions or attributes even if source code barely changed. You should:

1. Determine target class file versions.
2. Check the bytecode library's support matrix.
3. Run tests on the exact target JDK/vendor.
4. Verify verification, linking, loading, and behavior of transformed classes.
5. Test records, sealed classes, lambdas, modules, and preview features if used by the application.

### 12.3. Multi-Release JARs and Specialized Classloaders

A multi-release JAR can contain different class implementations per JDK version. Agents should not assume every runtime sees the exact same byte array. Application servers, OSGi, plugin frameworks, and custom classloaders can also alter how classes are located and defined.

## 13. Security of Java Agents

An agent can inspect and alter application bytecode. An untrusted agent can:

- Read in-memory data, requests, tokens, or credentials.
- Alter authentication or authorization logic.
- Inject network calls or exfiltrate data.
- Alter method return values, exceptions, and control flow.
- Log stack traces or sensitive payloads.
- Cause denial of service via CPU, allocations, locks, or I/O.

Because an agent runs inside the application process, it should never be treated as an isolated plugin. Permitting agent loading grants a very high level of trust to the loaded code.

### 13.1. Managing Agent Provenance

Before deployment:

- Use only agents from approved repositories or vendors.
- Verify artifact checksums or provenance.
- Pin versions rather than pulling `latest` dynamically at startup.
- Inspect manifests and dependency trees.
- Scan dependencies and enforce license/supply-chain controls per organizational policy.
- Record agent version and hash in deployment metadata.

JAR signing is only meaningful when the deployment system actually verifies signatures and trust policies; the presence of a signature alone does not prove an agent is safe.

### 13.2. Controlling Dynamic Attach

Dynamic attach allows agents to load after a service is running. You should:

- Restrict which users/processes are permitted to attach.
- Disable or restrict attach where the environment does not require it.
- Prefer declared startup agents when continuous instrumentation is needed.
- Audit PID, operator, timestamp, agent path, and version.
- Monitor JDK warnings/flags related to dynamic agent loading.
- Never grant broad attach privileges to untrusted users.

### 13.3. Agents Are Not a Security Boundary

Do not use an agent as the sole mechanism to protect an application from other code in the same JVM. Another agent with equivalent privileges can alter the transformer chain or bytecode. True security boundaries must be enforced at the OS, container, process identity, filesystem, network, and deployment-control layers.

### 13.4. Secrets and Telemetry

Instrumentation can inadvertently capture:

- `Authorization` headers, cookies, or access tokens.
- Query parameters and request bodies.
- SQL statements containing data.
- Internal file paths and endpoints.
- Object field values.

Collect minimally, mask/redact by schema, and limit retention. Never dump full method arguments or object graphs without clear justification and data governance policies.

## 14. Performance and Stability

Instrumentation adds work to the execution path. Even a tiny probe inside a method invoked millions of times per second can introduce significant overhead.

### 14.1. Sources of Overhead

- Cost of invoking helper/probe code on every method entry/exit.
- Reading clocks or capturing stack traces.
- Allocations for event/context objects.
- Lock contention inside recorders.
- Synchronous I/O or network exporting.
- Larger bytecode impacting JIT compilation and the code cache.
- Slower startup from transforming many classes.
- Classloader/cache retention.

### 14.2. Reducing Overhead

- Instrument only necessary packages, classes, and methods.
- Use sampling or rate limiting where appropriate.
- Avoid per-event object allocations whenever possible.
- Use bounded asynchronous buffers/exporters with backpressure.
- Avoid global locks on hot paths.
- Never perform synchronous I/O inside advice code.
- Bound stack depth and payload sizes.
- Measure overhead via benchmarks and production canaries.

### 14.3. Preserving Semantics

A transformer must preserve original behavior:

- Preserve return values and exceptions.
- Do not swallow business exceptions.
- Preserve `synchronized`/monitor behavior.
- Do not reorder side effects.
- Avoid calling back into instrumented methods causing recursion.
- Ensure cleanup in `finally`.
- Take extra care with constructors, static initializers, and native methods.

Constructors are especially sensitive because bytecode rules govern `super()`/`this()` calls before the object is initialized. Do not insert arbitrary code before valid initialization points.

### 14.4. Failure Modes

An agent can:

- Cause startup to fail.
- Produce unverifiable classes.
- Trigger deadlocks via class loading or locks.
- Create memory/classloader leaks.
- Increase tail latency.
- Crash the JVM via faulty native/JVMTI code.

Agents should have an explicit fail-fast or fail-open policy designed for their purpose. For a security agent, failing open may bypass critical controls; for an observability agent, failing open may keep the application serving when telemetry breaks. This decision must be engineered and tested, not left to chance.

## 15. Testing Transformers and Agents

Testing should verify more than whether the callback executed. Inspect resulting bytecode and runtime semantics.

### 15.1. Transformer Unit Tests

- Target classes are instrumented per the filter.
- Out-of-scope classes return `null`.
- Input buffers are never mutated by the transformer.
- Output parses and passes bytecode verification.
- Repeated transformations do not produce duplicate instrumentation.
- Multiple classloaders loading the same class name are handled accurately.
- `null` bootstrap loader is handled properly.
- Classes under redefine/retransform follow the appropriate branch.

### 15.2. Integration Tests on a Real JVM

Run a test process with:

~~~bash
java -javaagent:agent.jar=test-mode -jar agent-integration-tests.jar
~~~

Verify:

- Agent manifest and `premain`.
- Startup ordering alongside other agents.
- Class loading before and after transformer registration.
- Retransformation and redefinition capabilities.
- Module access on JDK 9+.
- Lowest and highest JDKs in the support matrix.
- Application servers or custom classloaders, if applicable.

### 15.3. Performance Tests

Measure a baseline without the agent and a run with the agent under equivalent workloads:

- Throughput.
- p50/p95/p99 latency.
- CPU utilization.
- Allocation rate and GC frequency.
- Startup time.
- Heap/native memory.
- JFR execution samples and lock contention.

Do not rely solely on a single-method microbenchmark if the agent instruments many packages and threads in production.

## 16. Diagnosing Agent/Instrumentation Issues

### 16.1. Agent Fails to Load

Check:

1. JAR path and read permissions.
2. Manifest has the right `Premain-Class` or `Agent-Class`.
3. Entry class has exact package/name and method signature.
4. Agent dependencies can be loaded.
5. Agent bytecode is compatible with the JDK.
6. For dynamic attach, the Attach API and attach mechanism are supported.

### 16.2. Classes Are Not Instrumented

Common causes:

- Class loaded before the transformer was registered.
- Class name filter does not use the internal slash-separated name.
- Class was loaded by a different classloader.
- Class is not modifiable.
- Transformer was removed or capability was not enabled.
- Event/agent only triggers on certain code paths.

Check class loading logs:

~~~bash
java -Xlog:class+load=info,class+unload=info -javaagent:agent.jar -jar app.jar
~~~

Unified logging applies from JDK 9+; on older JDKs, use the class-loading logging flags appropriate to that version.

### 16.3. `VerifyError` or `ClassFormatError`

Causes:

- Invalid `StackMapTable`.
- Incorrect max stack or max locals.
- Wrong branch offsets or exception tables.
- Corrupted constant pool or attributes.
- Bytecode library does not support the class file version.
- Advice injected into invalid constructor or control-flow positions.

Resolutions:

- Record the class name and agent version.
- Save transformed bytes in a controlled test environment.
- Use a bytecode disassembler/verifier.
- Reproduce on the exact JDK and dependencies.
- Narrow transformation scope to isolate the offending method.

Do not enable bytecode dumping containing sensitive logic or data in production without storage controls.

### 16.4. Module Access Errors

When encountering `IllegalAccessError` or `InaccessibleObjectException`:

- Identify the modules containing the target and helper.
- Identify missing reads/exports/opens edges.
- Inspect `--add-exports`, `--add-opens`, or `redefineModule`.
- Open only required packages and narrow the target module.

### 16.5. Classloader Leaks

If Metaspace or loaded class counts climb after each reload:

- Inspect classloader statistics.
- Audit agent static caches.
- Look for references from agent/system loaders to plugin loaders.
- Unregister listeners/transformers and clear registries by lifecycle.
- Use heap dumps and Path to GC Roots to identify what retains the classloader.

## 17. Deploying Agents in Production Environments

A repeatable workflow:

1. Define the question requiring observation or modification.
2. Choose between a startup agent and dynamic attach.
3. Define the JDK/vendor/classloader/module support matrix.
4. Pin agent and bytecode library versions.
5. Verify manifest, checksums, and dependencies.
6. Instrument only required classes and methods.
7. Test bytecode verification, semantics, and repeated transformations.
8. Measure overhead with representative workloads.
9. Deploy canary and observe latency, CPU, and GC.
10. Record agent version, flags, and transformation scope.
11. Prepare a disable/rollback plan.
12. Re-verify after upgrading the JDK or agent.

### 17.1. Sample Startup Configuration

~~~bash
java \
  -javaagent:/opt/agents/observability-agent.jar=service=orders,mode=production \
  -Xms1g -Xmx2g \
  -jar service.jar
~~~

Record the effective configuration in deployment metadata. Avoid placing secrets in agent arguments because they can appear in command lines or diagnostic outputs.

### 17.2. Sample Dynamic Diagnostic Attach

~~~bash
jcmd <pid> JFR.start name=agent-check settings=profile duration=60s
~~~

If attaching an agent is necessary, use an approved tool, verify the PID and process identity, record the agent path/hash, and audit the operator. Do not use dynamic attach as the default deployment mechanism when a startup agent is more appropriate.

## 18. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Java agents and JVMTI agents are the same | Java agents use the Instrumentation API; JVMTI agents use a native interface |
| `-javaagent` runs after application `main` | `premain` runs before application `main` |
| Dynamic attach and startup agents work identically | They use different entry points, timing, and policies |
| Registering a transformer modifies all already-loaded classes | Already-loaded classes require retransformation/redefinition if supported |
| `transform()` mutates input bytes directly | Allocate a separate output byte array; return `null` if unchanged |
| `className` uses dot notation | It uses internal slash-separated names |
| Every class is modifiable | The JVM has special or unmodifiable classes |
| Retransform re-reads `.class` files from disk | The JVM uses stored initial bytes and the runtime pipeline per API |
| Retransform always re-invokes every transformer | Incapable transformers reuse cached outputs; capable ones are re-invoked |
| Redefine can freely add fields or methods | Standard instrumentation enforces strict schema limits |
| Redefine immediately switches running threads to new bytecode | Active frames may continue old bytecode; new invocations use the new definition |
| A transformer exception always fails class loading | Transformer exceptions are treated as no transformation; invalid output bytecode can still fail loading/verification |
| Agents only have permission to read metrics | Agents can read and modify behavior inside the JVM |
| Adding helper JARs to the bootstrap classpath is always safe | Risks namespace collisions, visibility issues, conflicts, and global classloader pollution |
| JDK upgrades do not affect agents | Class file versions, module access, and bytecode libraries can change |
| A signed JAR is guaranteed safe | Trust policies and actual provenance verification are required |
| Agent overhead is negligible | Probes on hot paths can substantially increase tail latency and allocations |
| Removing a transformer automatically reverts bytecode | Removal only prevents future transforms; reverting classes requires a separate strategy |

## Key Takeaways

Java agents use `premain` via the `-javaagent` startup option or `agentmain` via dynamic attach. Agents receive `Instrumentation` to register `ClassFileTransformer` instances, inspect classes, and request retransformation/redefinition when permitted by the JVM. Transformers receive class bytes, returning `null` if unchanged or a new byte array if transformed; the final bytecode must remain valid with respect to class file version, the verifier, classloaders, and the module system.

Load-time transformation applies when a class is defined; retransformation re-runs the pipeline based on transformer capabilities; redefinition accepts replacement bytecode. Operations on already-loaded classes carry schema restrictions and do not automatically switch active stack frames to new bytecode. Multiple agents can interact via the transformer chain, requiring idempotent, thread-safe transformations and combined testing.

Agents execute with process privileges and can inspect or alter application logic. Load only artifacts with verified provenance, restrict dynamic attach, protect telemetry data, measure overhead, and prepare rollback paths. Whenever upgrading the JDK, bytecode libraries, or framework classloaders, re-verify the compatibility matrix and test on the actual target runtime.
